// Lewis inversion for forward-normalized Heston calls and puts.
#include <cmath>
#include <complex>
#include <numbers>

namespace {
using C = std::complex<double>;
struct Parameters {
  double v0, kappa, theta, xi, rho;
  C shifted(double u, double t) const {
    // At z = u - i/2, z^2 + iz is real and positive.
    const double q = u * u + .25, variance = xi * xi;
    const C b = kappa - rho * xi * C(.5, u);
    const C d = std::sqrt(b * b + variance * q);
    const C diff = -variance * q / (b + d);
    const C g = diff / (b + d);
    const C e = std::exp(-d * t);
    const C drift = diff * t - 2. * std::log((1. - g * e) / (1. - g));
    return std::exp(
        (kappa * theta * drift + v0 * diff * (1. - e) / (1. - g * e)) /
        variance);
  }
};
} // namespace
// One expiry per call. Evaluate the transform only once per integration node.
extern "C" int otm(const double *p, double t, int n, const double *strikes,
                   int count, const double *nodes, const double *weights,
                   double *result) {
  Parameters model{p[0], p[1], p[2], p[3], p[4]};
  if (!(model.v0 > 0 && model.theta > 0 && model.kappa > 0 && model.xi > 0 &&
        std::abs(model.rho) < 1 && t > 0 && n > 0 && count > 0))
    return 1;
  for (int j = 0; j < n; ++j)
    result[j] = 0;
  for (int i = 0; i < count; ++i) {
    const double u = nodes[i];
    const C phi = model.shifted(u, t) * weights[i] / (u * u + .25);
    for (int j = 0; j < n; ++j) {
      const double phase = u * strikes[j];
      result[j] += phi.real() * std::cos(phase) + phi.imag() * std::sin(phase);
    }
  }
  for (int j = 0; j < n; ++j) {
    const double k = strikes[j];
    result[j] = std::exp(std::min(k, 0.)) -
                std::exp(.5 * k) * result[j] / std::numbers::pi;
    if (!std::isfinite(result[j]))
      return 2;
  }
  return 0;
}
