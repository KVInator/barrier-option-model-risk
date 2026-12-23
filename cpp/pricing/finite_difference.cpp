// Backward Heston equation in log spot and variance, Douglas ADI increments.
#include "core/arguments.hpp"
#include "models/heston.hpp"
#include <algorithm>
#include <iomanip>
#include <iostream>
using namespace barrier;

namespace {
using Field = std::vector<double>;
struct Row {
  double lo = 0, hi = 0, discount = 0;
  double apply(const Field &u, int k, int stride) const {
    return (lo ? lo * (u[k - stride] - u[k]) : 0) +
           (hi ? hi * (u[k + stride] - u[k]) : 0) - discount * u[k];
  }
};
struct Factor {
  double left, inv, right;
  Factor() = default;
  Factor(Row a, double w, double prev) {
    left = -w * a.lo;
    inv = 1 / (1 + w * (a.lo + a.hi + a.discount) - left * prev);
    right = -w * a.hi * inv;
  }
};

class Surface {
  Heston h;
  int nx, nv, origin, wall;
  double dx, dt;
  bool upper, continuous;
  Field v, u, d;
  std::vector<Row> xop, vop;
  std::vector<Factor> xlu, vlu;
  void assemble() {
    for (int j = 0; j < nv; ++j) {
      double a = v[j], mu = h.rate - h.yield - .5 * a,
             b = h.kappa * (h.theta - a);
      double l = std::max(a / dx, std::abs(mu));
      xop[j] = {(l - mu) / (2 * dx), (l + mu) / (2 * dx), h.rate};
      if (j == 0)
        vop[j].hi = b / v[1];
      else if (j == nv - 1)
        vop[j].lo = -b / (a - v[j - 1]);
      else {
        double m = a - v[j - 1], p = v[j + 1] - a;
        double var = std::max({h.xi * h.xi * a, b * p, -b * m});
        vop[j] = {(var - b * p) / (m * (m + p)), (var + b * m) / (p * (m + p)),
                  0};
      }
      vlu[j] = Factor(vop[j], .65 * dt, j ? vlu[j - 1].right : 0);
      for (int i = 0; i < nx; ++i) {
        int k = j * nx + i;
        xlu[k] = Factor(i && i + 1 < nx ? xop[j] : Row{0, 0, h.rate}, .65 * dt,
                        i ? xlu[k - 1].right : 0);
      }
    }
  }
  void advance() {
    for (int j = 0; j < nv; ++j) {
      double cross = j && j + 1 < nv ? h.rho * h.xi * v[j] /
                                           (2 * dx * (v[j + 1] - v[j - 1]))
                                     : 0;
      int start = j * nx;
      for (int i = 0; i < nx; ++i) {
        int k = start + i;
        double ax = -h.rate * u[k];
        if (i && i + 1 < nx) {
          ax = xop[j].apply(u, k, 1);
          if (cross)
            ax += cross * (u[k + nx + 1] - u[k + nx - 1] - u[k - nx + 1] +
                           u[k - nx - 1]);
        }
        double rhs = dt * (ax + vop[j].apply(u, k, nx));
        d[k] = (rhs - (i ? xlu[k].left * d[k - 1] : 0)) * xlu[k].inv;
      }
      for (int k = start + nx - 2; k >= start; --k)
        d[k] -= xlu[k].right * d[k + 1];
    }
    for (int j = 0; j < nv; ++j)
      for (int k = j * nx; k < (j + 1) * nx; ++k)
        d[k] = (d[k] - (j ? vlu[j].left * d[k - nx] : 0)) * vlu[j].inv;
    for (int j = nv - 1; j >= 0; --j)
      for (int k = j * nx; k < (j + 1) * nx; ++k) {
        if (j + 1 < nv)
          d[k] -= vlu[j].right * d[k + nx];
        u[k] += d[k];
      }
  }
  void observe() {
    for (int j = 0; j < nv; ++j) {
      auto line = u.begin() + j * nx;
      if (upper)
        std::fill(line + wall, line + nx, 0.);
      else
        std::fill(line, line + wall + 1, 0.);
    }
  }

public:
  Surface(Heston model, bool up, bool cont, int cells, int levels, int steps,
          double width, double cap)
      : h(model), nv(0), dt(0), upper(up), continuous(cont) {
    h.validate();
    if (cells < 2 || cells > 100 || levels < 2 || levels > 500 || steps < 1 ||
        steps > 20000 ||
        !(width >= .2 && width <= 2 && cap > std::max(h.initial, h.theta) &&
          cap < 20))
      throw std::invalid_argument("Invalid PDE mesh");
    nv = levels + 1;
    dt = h.years / steps;
    dx = std::abs(std::log(up ? 1.05 : .95)) / (cells + (cont ? 0. : .5));
    int n = std::ceil(width / dx);
    origin = cont && !up ? cells : n;
    nx = origin + 1 + (cont && up ? cells : n);
    wall = origin + (up ? 1 : -1) * (cells + (cont ? 0 : 1));
    v.resize(nv);
    u.resize(nx * nv);
    d.resize(u.size());
    xlu.resize(u.size());
    vlu.resize(nv);
    xop.resize(nv);
    vop.resize(nv);
    for (int j = 0; j < nv; ++j)
      v[j] = cap * j * j / levels / levels;
    assemble();
  }
  double solve(int sign, int observations, int steps, double strike = 100.,
               double spot = 100.) {
    if (observations < 0 || observations > steps ||
        (observations && steps % observations))
      throw std::invalid_argument("Misaligned PDE observations");
    for (int j = 0; j < nv; ++j)
      for (int i = 0; i < nx; ++i)
        u[j * nx + i] = std::max(
            0., sign * (100 * std::expm1(dx * (i - origin)) + (100 - strike)));
    observe();
    for (int t = 1; t <= steps; ++t) {
      advance();
      if (continuous || t % (steps / observations) == 0)
        observe();
    }
    int j = std::upper_bound(v.begin(), v.end(), h.initial) - v.begin();
    double weight = (h.initial - v[j - 1]) / (v[j] - v[j - 1]);
    // Interpolate only the initial state. The cash grid and wall stay fixed.
    double pos = origin + std::log(spot / 100.) / dx;
    if (!(pos >= 1 && pos < nx - 2))
      throw std::invalid_argument("Spot outside interpolation grid");
    int start = int(pos) - 1;
    double price = 0;
    for (int i = start; i < start + 4; ++i) {
      double basis = 1;
      for (int k = start; k < start + 4; ++k)
        if (k != i)
          basis *= (pos - k) / (i - k);
      price += basis * std::lerp(u[(j - 1) * nx + i], u[j * nx + i], weight);
    }
    if (!std::isfinite(price))
      throw std::runtime_error("PDE instability");
    return price;
  }
};
} // namespace
int main(int argc, char **argv) try {
  if (argc != 13 && argc != 16 && argc != 17)
    throw std::invalid_argument(
        "Expected rate v0 kappa theta xi rho obs cells levels steps width cap "
        "[yield years strike [spot]]");
  Heston h{100,           read(argv[1]), 0,
           30. / 365,     read(argv[2]), read(argv[3]),
           read(argv[4]), read(argv[5]), read(argv[6])};
  double strike = 100.;
  if (argc >= 16) {
    h.yield = read(argv[13]);
    h.years = read(argv[14]);
    strike = read(argv[15]);
    if (!(strike > 0 && std::isfinite(strike)))
      throw std::invalid_argument("Invalid normalized strike");
  }
  int obs = read<int>(argv[7]), steps = read<int>(argv[10]);
  double spot = argc == 17 ? read(argv[16]) : 100.;
  if (argc == 17 && (!obs || !(spot > 95 && spot < 105)))
    throw std::invalid_argument("Expected live discrete spot");
  for (bool up : {false, true}) {
    Surface grid(h, up, obs == 0, read<int>(argv[8]), read<int>(argv[9]), steps,
                 read(argv[11]), read(argv[12]));
    for (int sign : {1, -1})
      std::cout << std::setprecision(17) << (up ? "up" : "down") << ","
                << (sign == 1 ? "call" : "put") << ","
                << grid.solve(sign, obs, steps, strike, spot) << "\n";
  }
} catch (const std::exception &e) {
  std::cerr << e.what() << "\n";
  return 1;
}
