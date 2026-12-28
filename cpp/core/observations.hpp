#pragma once
#include "core/pricing.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace barrier {
// Include entry. All observations and thresholds use the same units.
class ObservedRange {
  double minimum, maximum;

public:
  explicit ObservedRange(double entry = 0) : minimum(entry), maximum(entry) {}
  bool observe(double value) {
    if (!std::isfinite(value))
      throw std::overflow_error("Nonfinite monitored observation");
    if (value >= minimum && value <= maximum)
      return false;
    minimum = std::min(minimum, value);
    maximum = std::max(maximum, value);
    return true;
  }
  bool touched(Side side, double threshold) const {
    return side == Side::Down ? minimum <= threshold : maximum >= threshold;
  }
};
} // namespace barrier
