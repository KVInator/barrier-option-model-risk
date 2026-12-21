// Lewis inversion for forward-normalized Heston calls and puts.
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <numbers>
#include <vector>

namespace {
using C = std::complex<double>;
// Strike phases stay fixed through every optimizer evaluation. Bound the
// cache to eight small grids per worker and compare values, never addresses.
struct Grid {
  std::vector<double> nodes, strikes;
  std::vector<C> phases;
};

const C *lookup(const double *u, int count, const double *k, int n) {
  if (count != 192 || n > 512)
    return nullptr;
  thread_local std::array<Grid, 8> grids;
  thread_local unsigned next = 0;
  for (const auto &grid : grids)
    if (std::equal(grid.strikes.begin(), grid.strikes.end(), k, k + n) &&
        std::equal(grid.nodes.begin(), grid.nodes.end(), u, u + count))
      return grid.phases.data();
  auto &grid = grids[next++ % grids.size()];
  grid.nodes.assign(u, u + count);
  grid.strikes.assign(k, k + n);
  grid.phases.resize(count * n);
  for (int i = 0; i < count; ++i)
    for (int j = 0; j < n; ++j) {
      const double x = u[i] * k[j];
      grid.phases[i * n + j] = C(std::cos(x), std::sin(x));
    }
  return grid.phases.data();
}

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
  if (!p || !strikes || !nodes || !weights || !result || !std::isfinite(t) ||
      !std::all_of(p, p + 5, [](double v) { return std::isfinite(v); }))
    return 1;
  Parameters model{p[0], p[1], p[2], p[3], p[4]};
  if (!(model.v0 > 0 && model.theta > 0 && model.kappa > 0 && model.xi > 0 &&
        std::abs(model.rho) < 1 && t > 0 && n > 0 && count > 0))
    return 1;
  const C *phases;
  try {
    phases = lookup(nodes, count, strikes, n);
  } catch (...) {
    return 3;
  }
  std::fill_n(result, n, 0.);
  for (int i = 0; i < count; ++i) {
    const double u = nodes[i];
    const C phi = model.shifted(u, t) * weights[i] / (u * u + .25);
    for (int j = 0; j < n; ++j) {
      if (phases) {
        const C z = phases[i * n + j];
        result[j] += phi.real() * z.real() + phi.imag() * z.imag();
        continue;
      }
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

// Batch sorted maturities so each optimizer evaluation crosses the ABI once.
// Offsets are exclusive ends into the contiguous strike and output arrays.
extern "C" int surface_otm(const double *parameters, int expiries,
                           const int *ends, const double *years,
                           const double *scales, int size,
                           const double *strikes, int count,
                           const double *nodes, const double *weights,
                           double *result) {
  if (!ends || !years || !scales || !strikes || !result || expiries < 1 ||
      size < expiries)
    return 1;
  int start = 0;
  for (int i = 0; i < expiries; ++i) {
    const int end = ends[i];
    if (end <= start || end > size || !(scales[i] > 0) ||
        !std::isfinite(scales[i]) || (i && years[i] <= years[i - 1]))
      return 1;
    const int status = otm(parameters, years[i], end - start, strikes + start,
                           count, nodes, weights, result + start);
    if (status)
      return status;
    for (int j = start; j < end; ++j) {
      result[j] *= scales[i];
      if (!std::isfinite(result[j]))
        return 2;
    }
    start = end;
  }
  return start == size ? 0 : 1;
}
