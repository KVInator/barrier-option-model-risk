// Flat, caller-owned buffers. No pointers or exceptions escape a valuation.
#include "pricing/monitored.hpp"
#include <cstdio>
#include <limits>

using namespace barrier;
namespace {
constexpr size_t columns = 24;
constexpr size_t max_rows = 1000000;
} // namespace

// Arguments are nine Heston fields in declaration order, then strikes,
// percentage distances and nested schedule counts in separate arrays.
extern "C" int barrier_batch_v1(const double *model, int euler, int first_touch,
                                unsigned steps, std::uint64_t paths,
                                std::uint64_t seed, const double *strikes,
                                size_t n, const double *distances, size_t m,
                                const unsigned *obs, size_t s, double *output,
                                size_t capacity, char *error,
                                size_t length) noexcept {
  try {
    if (!model || !strikes || !distances || !obs || !output || !n || !m || !s ||
        n > max_rows / 8 / m / s || capacity != 8 * n * m * s * columns ||
        paths > (1ULL << 53) || (euler != 0 && euler != 1))
      throw std::invalid_argument(
          "Invalid batch dimensions, scheme or path count");
    Heston h{model[0], model[1], model[2], model[3], model[4],
             model[5], model[6], model[7], model[8]};
    h.validate();
    std::vector<Barrier> levels;
    for (size_t i = 0; i < m; ++i) {
      const double d = distances[i] / 100;
      if (!(d > 0 && d < 1))
        throw std::invalid_argument(
            "Barrier distance must be between 0 and 100 percent");
      levels.push_back({Side::Down, h.spot * (1 - d)});
      levels.push_back({Side::Up, h.spot * (1 + d)});
    }
    const auto results = monitored_batch(
        h, euler ? Scheme::FullTruncation : Scheme::MartingaleQE,
        {steps, paths, seed}, {strikes, strikes + n}, levels, {obs, obs + s},
        first_touch != 0);
    for (size_t i = 0; i < n; ++i) {
      const auto &study = results[i];
      for (const auto &r : study.rows) {
        for (bool out : {false, true}) {
          const auto &leg = out ? r.out : r.in;
          const auto &change = out ? r.out_difference : r.in_difference;
          const auto count = out ? paths - r.hits : r.hits;
          const double conditional =
              count ? leg.mean * (double(paths) / count)
                    : std::numeric_limits<double>::quiet_NaN();
          const double row[] = {double(r.observations),
                                double(r.right == Right::Put),
                                double(r.barrier.side == Side::Up),
                                r.barrier.level,
                                double(out),
                                leg.mean,
                                leg.se,
                                double(leg.positive),
                                double(r.hits),
                                r.vanilla.mean,
                                r.vanilla.se,
                                r.lost.mean,
                                r.lost.se,
                                double(r.lost.positive),
                                r.parity,
                                study.negative_fraction,
                                study.zero_fraction,
                                strikes[i],
                                r.mean_first_touch,
                                conditional,
                                change.mean,
                                change.se,
                                half_width(leg.se, leg.positive, 1.96),
                                double(i)};
          static_assert(std::size(row) == columns);
          output = std::copy_n(row, columns, output);
        }
      }
    }
    return 0;
  } catch (const std::exception &e) {
    if (error && length)
      std::snprintf(error, length, "%s", e.what());
    return 1;
  } catch (...) {
    return 2;
  }
}
