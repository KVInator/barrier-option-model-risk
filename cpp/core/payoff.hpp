#pragma once
#include "core/pricing.hpp"
#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace barrier {
inline std::array<double, 2> discounted_payoffs(double spot, double strike,
                                                double discount) {
  if (!std::isfinite(spot) || spot < 0 || !std::isfinite(discount) ||
      discount <= 0)
    throw std::overflow_error("Invalid terminal spot or discount");
  const double intrinsic = spot - strike;
  return {discount * std::max(intrinsic, 0.),
          discount * std::max(-intrinsic, 0.)};
}
} // namespace barrier
