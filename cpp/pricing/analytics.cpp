#include "core/pricing.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
#include <numbers>
#include <stdexcept>

namespace barrier {
void Market::validate(double strike) const {
  for (double x : {spot, volatility, years, strike})
    if (!std::isfinite(x) || x <= 0)
      throw std::invalid_argument(
          "Spot, volatility, time and strike must be finite and positive");
  if (!std::isfinite(rate) || !std::isfinite(yield))
    throw std::invalid_argument("Invalid carry");
}
bool Barrier::touched(double spot) const {
  if (!std::isfinite(spot) || spot <= 0)
    throw std::invalid_argument("Invalid observation");
  if (!std::isfinite(level) || level <= 0)
    throw std::invalid_argument("Invalid barrier");
  return side == Side::Down ? spot <= level : spot >= level;
}
namespace {
using Real = long double;
constexpr Real inf = std::numeric_limits<Real>::infinity();
// Truncated Gaussian mass, using the complementary tail on the right.
Real mass(Real a, Real b) {
  if (a >= b)
    return 0;
  if (a > 0)
    return mass(-b, -a);
  const auto cdf = [](Real x) { return std::erfc(-x / std::sqrt(2.L)) / 2; };
  return cdf(b) - cdf(a);
}
// Normal upper tail with the Gaussian exponential factored out.
// Beyond 12 standard deviations the Mills series reaches machine precision.
Real scaled_tail(Real x) {
  if (x < 12)
    return std::exp(x * x / 2) * std::erfc(x / std::sqrt(2.L)) / 2;
  Real term = 1, sum = 1;
  for (int n = 1; n <= 32; ++n) {
    term *= -(2 * n - 1) / (x * x);
    sum += term;
    if (std::abs(term) <= std::numeric_limits<Real>::epsilon())
      break;
  }
  return sum / (x * std::sqrt(2 * std::numbers::pi_v<Real>));
}

struct Kernel {
  Real s, k, v, mu, discount;
  Right right;
  Kernel(const Market &m, double strike, Right kind)
      : s(m.spot), k(strike), v(m.volatility * std::sqrt(Real(m.years))),
        mu((Real(m.rate) - m.yield) * m.years - v * v / 2),
        discount(std::exp(-Real(m.rate) * m.years)), right(kind) {}
  // The reflected mean can lie far beyond the wall. Combine the image
  // weight with the Gaussian at the wall BEFORE taking either exponential.
  Real reflected(Real wall, Real lo, Real hi) const {
    if (right == Right::Call)
      lo = std::max(lo, std::log(k / s));
    else
      hi = std::min(hi, std::log(k / s));
    if (lo >= hi)
      return 0;
    auto tail = [&](Real endpoint, Real drift) -> Real {
      if (!std::isfinite(endpoint))
        return 0;
      const Real z = (wall - drift) / v;
      const Real distance = std::abs(endpoint - wall) / v;
      const Real offset = std::abs(wall + drift) / v;
      return std::exp(-z * z / 2 - distance * (offset + distance / 2)) *
             scaled_tail(offset + distance);
    };
    auto integral = [&](Real drift) {
      return std::abs(tail(lo, drift) - tail(hi, drift));
    };
    const Real stock = s * std::exp(mu + v * v / 2) * integral(mu + v * v);
    const Real cash = k * integral(mu);
    return discount * (right == Right::Call ? stock - cash : cash - stock);
  }

  // Discounted integral over log(S_T/S_0) with a shifted origin.
  Real value(Real shift, Real lo, Real hi) const {
    Real cutoff = std::log(k / s);
    if (right == Right::Call)
      lo = std::max(lo, cutoff);
    else
      hi = std::min(hi, cutoff);
    if (lo >= hi)
      return 0;
    const Real mean = mu + shift;
    const Real a = (lo - mean) / v, b = (hi - mean) / v;
    Real cash = k * mass(a, b);
    Real stock = s * std::exp(mean + v * v / 2) * mass(a - v, b - v);
    return discount * (right == Right::Call ? stock - cash : cash - stock);
  }
};
} // namespace
double vanilla(const Market &m, double strike, Right right) {
  m.validate(strike);
  double price = Kernel(m, strike, right).value(0, -inf, inf);
  if (!std::isfinite(price) || price < 0)
    throw std::overflow_error("Invalid vanilla price");
  return price;
}
Split continuous(const Market &m, double strike, Right right, Barrier barrier) {
  const double plain = vanilla(m, strike, right);
  if (barrier.touched(m.spot))
    return {plain, plain, 0};
  const Kernel kernel(m, strike, right);
  const Real b = std::log(Real(barrier.level) / m.spot);
  const Real lo = b < 0 ? b : -inf, hi = b < 0 ? inf : b;
  const Real exponent = 2 * b * kernel.mu / (kernel.v * kernel.v);
  // Both tilted and untilted image means must be outside the safe domain.
  const Real image =
      exponent > 300 && b * (b + kernel.mu + kernel.v * kernel.v) > 0
          ? kernel.reflected(b, lo, hi)
          : std::exp(exponent) * kernel.value(2 * b, lo, hi);
  double out = kernel.value(0, lo, hi) - image;
  if (!std::isfinite(out) || out < -1e-11 * m.spot ||
      out > plain + 1e-11 * m.spot)
    throw std::overflow_error("Unstable reflection integral");
  out = std::clamp(out, 0., plain);
  return {plain, plain - out, out};
}
} // namespace barrier
