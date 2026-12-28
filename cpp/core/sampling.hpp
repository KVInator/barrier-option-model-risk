#pragma once
#include "core/pricing.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <numbers>
#include <random>
#include <stdexcept>

namespace barrier {
class Normal {
  std::mt19937_64 engine;
  double spare{};
  bool ready = false;

public:
  double uniform() {
    return (static_cast<double>(engine() >> 12) + 0.5) * 0x1p-52;
  }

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
inline double half_width(double se, std::uint64_t support, double critical) {
  return support >= 30 && se > 0 ? critical * se
                                 : std::numeric_limits<double>::quiet_NaN();
}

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
    if (count < 2)
      throw std::logic_error("Need two paths to estimate uncertainty");
    if (!std::isfinite(mean) || !std::isfinite(m2) || m2 < 0)
      throw std::overflow_error("Invalid sample moments");
    return {mean, std::sqrt(m2 / (count - 1) / count), positive};
  }
};
} // namespace barrier
