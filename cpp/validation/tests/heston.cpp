#include "models/heston.hpp"
#include <stdexcept>
using namespace barrier;
namespace {
void check(bool ok, const char *reason) {
  if (!ok)
    throw std::runtime_error(reason);
}
void confidence(Estimate e, double target) {
  check(std::abs(e.mean - target) <= 6 * e.se + 1e-11,
        "Unexpected sampling residual");
}
void test_limit(Scheme scheme) {
  Heston h{100, .03, .01, 1, .04, 2, .04, 0, -.7};
  Grid g{12, 32768, 512};
  auto pair = simulate(h, scheme, g, {100}).prices.front();
  Market m{100, .03, .01, .2, 1};
  auto bs = simulate(m, 100, 95, 105, g);
  check(std::abs(pair.call.mean - bs[0].vanilla.mean) < 1e-10,
        "Constant variance path mismatch");
  confidence(pair.put, vanilla(m, 100, Right::Put));
  h.initial = .09;
  m.volatility = std::sqrt(.04 + .05 * (1 - std::exp(-2.)) / 2);
  confidence(simulate(h, scheme, g, {100}).prices.front().call,
             vanilla(m, 100, Right::Call));
}
void test_moments(Scheme scheme) {
  Heston h{100, .03, .01, .25, .04, 2, .04, .3, -.7};
  check(h.feller(), "Regular regime");
  auto result = simulate(h, scheme, {64, 65536, 171}, {90, 100, 110});
  confidence(result.discounted_spot, 100 * std::exp(-.0025));
  confidence(result.terminal_variance, h.mean_variance());
  for (auto pair : result.prices) {
    const double parity =
        result.discounted_spot.mean - pair.strike * std::exp(-.0075);
    check(std::abs(pair.call.mean - pair.put.mean - parity) < 1e-10,
          "Sample parity");
  }
  h.xi = .9;
  check(!h.feller(), "Stress regime");
  auto stress = simulate(h, scheme, {1, 65536, 42}, {100});
  confidence(stress.discounted_spot, 100 * std::exp(-.0025));
  confidence(stress.terminal_variance, h.mean_variance());
  if (scheme == Scheme::MartingaleQE) {
    check(stress.negative_fraction == 0 && stress.zero_fraction > 0,
          "QE mixture");
  } else
    check(stress.negative_fraction > 0, "Unprojected Euler update");
}
} // namespace
int main() {
  for (auto scheme : {Scheme::FullTruncation, Scheme::MartingaleQE}) {
    test_limit(scheme);
    test_moments(scheme);
  }
}
