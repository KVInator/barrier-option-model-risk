// A common path across spot bumps keeps the covariance of barrier switches.
#include "core/observations.hpp"
#include "core/payoff.hpp"
#include "models/heston.hpp"
#include <cstdio>

using namespace barrier;

// Each scheduled close is a one-based step index. Store one trajectory for
// inspection and only payoff pairs and hit indicators for the remaining paths.
extern "C" int scenario_v1(const double *model, int euler, unsigned steps,
                           unsigned paths, std::uint64_t seed,
                           const unsigned *closes, size_t count,
                           const double *spots, size_t n, double strike,
                           double level, int up, int put, double *out,
                           size_t capacity, double *trace, size_t length,
                           char *error, size_t size) noexcept {
  try {
    if (!model || !closes || !spots || !out || !trace || !count ||
        count > steps || paths < 2 || !n || n > 256 || steps > 100000 ||
        paths > 1000000 || capacity != 3ULL * n * paths ||
        length != 2ULL * (steps + 1) || unsigned(euler) > 1 ||
        unsigned(up) > 1 || unsigned(put) > 1 || !std::isfinite(strike) ||
        strike <= 0 || level <= 0 || !std::isfinite(level))
      throw std::invalid_argument("Invalid scenario buffers or contract");
    for (size_t i = 0; i < count; ++i)
      if (!closes[i] || closes[i] > steps || (i && closes[i] <= closes[i - 1]))
        throw std::invalid_argument("Expected ordered observation steps");
    if (closes[count - 1] != steps)
      throw std::invalid_argument("Include expiry in the observation schedule");
    std::vector<double> thresholds;
    for (size_t i = 0; i < n; ++i) {
      if (!(spots[i] > 0 && std::isfinite(spots[i])))
        throw std::invalid_argument("Invalid bumped spot");
      thresholds.push_back(std::log(level) - std::log(spots[i]));
    }
    const Heston h{model[0], model[1], model[2], model[3], model[4],
                   model[5], model[6], model[7], model[8]};
    const auto scheme = euler ? Scheme::FullTruncation : Scheme::MartingaleQE;
    HestonStep step(h, scheme, steps);
    Normal rng(seed);
    const double discount = std::exp(-h.rate * h.years);
    trace[0] = h.spot;
    trace[1] = h.initial;
    for (unsigned p = 0; p < paths; ++p) {
      State state{0, h.initial};
      ObservedRange range;
      size_t next = 0;
      for (unsigned j = 1; j <= steps; ++j) {
        if (h.xi > 0 && !euler)
          step.advance_aligned(state, rng);
        else
          step.advance(state, rng);
        if (!p) {
          trace[2 * j] = h.spot * std::exp(state.log_return);
          trace[2 * j + 1] = state.variance;
        }
        if (j == closes[next]) {
          range.observe(state.log_return);
          ++next;
        }
      }
      const double growth = std::exp(state.log_return);
      for (size_t i = 0; i < n; ++i) {
        const double terminal = spots[i] * growth;
        const auto payoff = discounted_payoffs(terminal, strike, discount)[put];
        const bool hit =
            range.touched(up ? Side::Up : Side::Down, thresholds[i]);
        *out++ = hit;
        *out++ = payoff;
        *out++ = discount * terminal;
      }
    }
    return 0;
  } catch (const std::exception &e) {
    if (error && size)
      std::snprintf(error, size, "%s", e.what());
    return 1;
  } catch (...) {
    return 2;
  }
}
