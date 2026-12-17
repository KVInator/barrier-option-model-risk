#include "pricing.hpp"
#include <algorithm>
#include <cmath>
#include <limits>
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
struct Kernel {
  Real s, k, v, mu, discount;
  Right right;
  Kernel(const Market &m, double strike, Right kind)
      : s(m.spot), k(strike), v(m.volatility * std::sqrt(Real(m.years))),
        mu((Real(m.rate) - m.yield) * m.years - v * v / 2),
        discount(std::exp(-Real(m.rate) * m.years)), right(kind) {}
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
  const Real weight = std::exp(2 * b * kernel.mu / (kernel.v * kernel.v));
  double out = kernel.value(0, lo, hi) - weight * kernel.value(2 * b, lo, hi);
  if (!std::isfinite(out) || out < -1e-11 * m.spot ||
      out > plain + 1e-11 * m.spot)
    throw std::overflow_error("Unstable reflection integral");
  out = std::clamp(out, 0., plain);
  return {plain, plain - out, out};
}
} // namespace barrier
