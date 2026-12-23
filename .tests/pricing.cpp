#include "core/pricing.hpp"
#include <cmath>
#include <iostream>
#include <stdexcept>
using namespace barrier;
void require(bool condition, const char *msg) {
  if (!condition)
    throw std::runtime_error(msg);
}
void near(double value, double expected, double tol = 1e-10) {
  require(std::abs(value - expected) <= tol, "Price mismatch");
}
int main() {
  Market m{100, .05, 0, .2, 1};
  near(vanilla(m, 100, Right::Call), 10.450583572185565);
  near(vanilla(m, 100, Right::Put), 5.57352602225697);
  near(continuous(m, 100, Right::Call, {Side::Down, 90}).out, 8.66547165824567);
  for (double k : {80., 90., 100., 110., 120.}) {
    for (double q : {0., .08}) {
      m.yield = q;
      near(vanilla(m, k, Right::Call) - vanilla(m, k, Right::Put),
           100 * std::exp(-q) - k * std::exp(-.05));
      for (auto right : {Right::Call, Right::Put})
        for (auto side : {Side::Down, Side::Up}) {
          double prev = 0;
          for (double d : {0., 1., 5., 10., 30., 95.}) {
            auto v = continuous(m, k, right,
                                {side, 100 + (side == Side::Up ? d : -d)});
            near(v.in + v.out, v.vanilla);
            require(v.out >= prev - 1e-10 && v.in >= 0, "Monotonicity");
            if (d == 0)
              near(v.out, 0);
            prev = v.out;
          }
        }
    }
  }
  m.yield = .02;
  near(continuous(m, 110, Right::Call, {Side::Up, 110}).out, 0);
  near(continuous(m, 90, Right::Put, {Side::Down, 90}).out, 0);
  Grid grid{12, 65536, 2026};
  auto results = simulate(m, 100, 90, 110, grid);
  for (auto row : results) {
    near(row.max_parity_error, 0);
    near(row.in.mean + row.out.mean, row.vanilla.mean);
    near(row.vanilla.mean, vanilla(m, 100, row.right), 5 * row.vanilla.se);
    require(row.hits > 0 && row.hits < grid.paths, "Unexpected hits");
  }
  near(simulate(m, 100, 90, 110, grid)[0].out.mean, results[0].out.mean, 0);
  auto touched = simulate(m, 100, 100, 110, {1, 100, 42});
  require(touched[0].hits == 100, "Opening touch");
  near(touched[0].out.mean, 0);
  near(touched[0].bridge_out.mean, 0);
  auto upper = simulate(m, 100, 90, 100, {1, 100, 42});
  near(upper[3].bridge_in.mean, upper[3].vanilla.mean);
  for (unsigned steps : {1u, 5u, 21u}) {
    for (auto row : simulate(m, 100, 90, 110, {steps, 65536, 159})) {
      const auto ref = continuous(m, 100, row.right, row.barrier);
      near(row.bridge_in.mean, ref.in, 5 * row.bridge_in.se);
      near(row.bridge_out.mean, ref.out, 5 * row.bridge_out.se);
      near(row.bridge_parity_error, 0, 1e-11);
      require(row.bridge_out.mean <= row.out.mean + 1e-12 &&
                  row.bridge_in.mean >= row.in.mean - 1e-12,
              "Monitoring order");
      if (steps == 1 && row.right == Right::Call &&
          row.barrier.side == Side::Down) {
        near(row.in.mean, 0);
        require(row.bridge_in.mean > 0, "Missed intrastep excursions");
      }
    }
  }
  try {
    simulate(m, 100, 90, 110, {0, 10, 42});
    return 1;
  } catch (const std::invalid_argument &) {
  }
  std::cout << "Pricing checks passed\n";
}
