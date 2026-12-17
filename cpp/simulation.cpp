#include "pricing.hpp"
#include <algorithm>
#include <cmath>
#include <numbers>
#include <random>
#include <stdexcept>

namespace barrier {
namespace {
class Normal {
  std::mt19937_64 engine;
  double spare{};
  bool ready = false;
  double uniform() {
    return (static_cast<double>(engine() >> 12) + 0.5) * 0x1p-52;
  }

public:
  explicit Normal(std::uint64_t seed) : engine(seed) {}
  double next() {
    if (ready) {
      ready = false;
      return spare;
    }
    double radius = std::sqrt(-2 * std::log(uniform()));
    double angle = 2 * std::numbers::pi * uniform();
    spare = radius * std::sin(angle);
    ready = true;
    return radius * std::cos(angle);
  }
};
struct Moments {
  std::uint64_t count = 0, positive = 0;
  double mean = 0, m2 = 0;
  void add(double x) {
    if (!std::isfinite(x))
      throw std::overflow_error("Nonfinite payoff");
    positive += x > 0;
    const double d = x - mean;
    mean += d / ++count;
    m2 += d * (x - mean);
  }
  Estimate summary() const {
    return {mean, std::sqrt(m2 / (count - 1) / count), positive};
  }
};
// Distances are positive on the safe side in log spot coordinates.
struct Bridge {
  double survival = 1, hit = 0;
  void advance(double start, double end, double variance) {
    if (start <= 0 || end <= 0) {
      survival = 0;
      hit = 1;
    } else if (survival > 0) {
      const double exponent = -2 * start * end / variance;
      // Accumulate first hits directly to retain very small knock-in weights.
      hit += survival * std::exp(exponent);
      survival *= -std::expm1(exponent);
    }
  }
};
struct Book {
  Moments plain, in, out, bridge_in, bridge_out;
  double bridge_error = 0;
  double error = 0;
  std::uint64_t hits = 0;
  void observe(double pv, bool hit, const Bridge &bridge) {
    const double ki = pv * bridge.hit, ko = pv * bridge.survival;
    bridge_in.add(ki);
    bridge_out.add(ko);
    bridge_error = std::max(bridge_error, std::abs(ki + ko - pv));
    const double active = hit ? pv : 0, surviving = hit ? 0 : pv;
    plain.add(pv);
    in.add(active);
    out.add(surviving);
    hits += hit;
    error = std::max(error, std::abs(active + surviving - pv));
  }
};
} // namespace
std::array<Result, 4> simulate(const Market &m, double strike, double lower,
                               double upper, Grid grid) {
  m.validate(strike);
  if (!grid.steps || grid.paths < 2 || lower >= upper)
    throw std::invalid_argument("Invalid grid or levels");
  const Barrier down{Side::Down, lower}, up{Side::Up, upper};
  const bool initial_down = down.touched(m.spot),
             initial_up = up.touched(m.spot);
  Normal noise(grid.seed);
  const double dt = m.years / grid.steps,
               diffusion = m.volatility * std::sqrt(dt);
  const double variance = diffusion * diffusion;
  if (!(variance > 0 && std::isfinite(variance)))
    throw std::invalid_argument("Invalid step variance");
  const double drift = (m.rate - m.yield) * dt - diffusion * diffusion / 2;
  const double discount = std::exp(-m.rate * m.years);
  const double low = std::log(lower / m.spot), high = std::log(upper / m.spot);
  std::array<Book, 4> books{};
  for (std::uint64_t i = 0; i < grid.paths; ++i) {
    double x = 0;
    Bridge lower_path, upper_path;
    bool below = initial_down, above = initial_up;
    for (std::uint32_t j = 0; j < grid.steps; ++j) {
      const double previous = x;
      x += drift + diffusion * noise.next();
      lower_path.advance(previous - low, x - low, variance);
      upper_path.advance(high - previous, high - x, variance);
      below |= x <= low;
      above |= x >= high;
    }
    double diff = m.spot * std::exp(x) - strike;
    for (int k = 0; k < 2; ++k) {
      double pv = discount * std::max(k == 0 ? diff : -diff, 0.);
      books[2 * k].observe(pv, below, lower_path);
      books[2 * k + 1].observe(pv, above, upper_path);
    }
  }
  std::array<Result, 4> result{};
  for (int j = 0; j < 4; ++j) {
    const auto &b = books[j];
    result[j] = {j < 2 ? Right::Call : Right::Put,
                 j % 2 ? up : down,
                 b.plain.summary(),
                 b.in.summary(),
                 b.out.summary(),
                 b.hits,
                 b.error,
                 b.bridge_in.summary(),
                 b.bridge_out.summary(),
                 b.bridge_error};
  }
  return result;
}
} // namespace barrier
