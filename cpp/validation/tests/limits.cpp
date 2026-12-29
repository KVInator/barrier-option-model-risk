#include "models/heston.hpp"
#include <stdexcept>
using namespace barrier;

namespace {
void check(bool condition) {
  if (!condition)
    throw std::runtime_error("Numerical limit failed");
}

template <class Error, class Action> void rejects(Action action) {
  try {
    action();
  } catch (const Error &) {
    return;
  }
  throw std::runtime_error("Invalid input accepted");
}

void reflection() {
  // Independent 60-digit integration of the discounted payoff times
  // conditional bridge survival over the terminal normal variate.
  Market market{100, .02, 0, .0001, 1};
  const auto call =
      continuous(market, 100, Right::Call, {Side::Up, 102.02013349257491});
  check(std::abs(call.out - .9841020525397458) < 1e-10);
  market.rate = -.02;
  const auto put =
      continuous(market, 100, Right::Put, {Side::Down, 98.0198668405762});
  check(std::abs(put.out - 1.0040628239063432) < 1e-10);

  for (double drift : {-.02, .02}) {
    const bool up = drift > 0;
    const auto side = up ? Side::Up : Side::Down;
    const auto right = up ? Right::Call : Right::Put;
    for (double vol : {1e-4, 1e-6, 1e-10}) {
      Market market{100, drift, 0, vol, 1};
      auto safe = continuous(market, 100, right, {side, up ? 105. : 95.});
      check(safe.vanilla > 1 && safe.in < 1e-10);
      auto hit = continuous(market, 100, right, {side, up ? 101. : 99.});
      check(hit.out < 1e-10);
      // At the median terminal spot the reflected term is small but nonzero.
      const double wall = 100 * std::exp(drift - vol * vol / 2);
      auto middle = continuous(market, 100, right, {side, wall});
      check(std::abs(middle.out / middle.vanilla - .5) < .01);
    }
  }
}

void short_expiry() {
  Market market{100, 0, 0, .2, 1e-10};
  for (double strike : {1., 100., 10000.}) {
    auto call = vanilla(market, strike, Right::Call);
    auto put = vanilla(market, strike, Right::Put);
    check(std::abs(call - put - (100 - strike)) < 1e-10);
  }
  auto near = continuous(market, 100, Right::Call,
                         {Side::Down, std::nextafter(100., 0.)});
  check(near.out < 1e-10);
  auto sparse = simulate(market, 10000, 100, 105, {1, 32, 17});
  check(sparse.front().hits == 32 && sparse.front().in.positive == 0);
}

void variance_limits() {
  for (double rho : {-1., 1.}) {
    Heston h{100, .02, 0, .1, 0, .1, .01, 2., rho};
    auto sample = simulate(h, Scheme::MartingaleQE, {8, 512, 77}, {100});
    check(sample.negative_fraction == 0 && sample.zero_fraction > 0);
    h.xi = 0;
    auto deterministic = simulate(h, Scheme::MartingaleQE, {8, 32, 77}, {100});
    check(std::abs(deterministic.terminal_variance.mean - h.mean_variance()) <
          1e-14);
  }
}
} // namespace

int main() {
  reflection();
  short_expiry();
  variance_limits();
  rejects<std::logic_error>([] { Moments{}.summary(); });
  rejects<std::overflow_error>([] {
    Moments m;
    m.add(1e300);
    m.add(-1e300);
    m.summary();
  });
  rejects<std::invalid_argument>([] { Barrier{Side::Down, 95}.touched(NAN); });
}
