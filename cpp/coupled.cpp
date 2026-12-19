// Aggregate fine Gaussian increments exactly over each coarse Euler interval.
#include "arguments.hpp"
#include "heston.hpp"
#include <algorithm>
#include <iomanip>
#include <iostream>
using namespace barrier;
namespace {
struct Trajectory {
  State state;
  double low = 0, high = 0;
  void observe() {
    low = std::min(low, state.log_return);
    high = std::max(high, state.log_return);
  }
  double pv(bool up, bool call, bool knock_in) const {
    bool hit = up ? high >= std::log(1.05) : low <= std::log(.95);
    return hit == knock_in
               ? 100 * std::max(0.,
                                (call ? 1 : -1) * std::expm1(state.log_return))
               : 0.;
  }
};
struct Level {
  unsigned n;
  HestonStep step;
  Trajectory path{};
  double a = 0, b = 0;
  Level(Heston h, unsigned steps)
      : n(steps), step(h, Scheme::FullTruncation, n) {}
  void update(double z, double orth, unsigned i, unsigned ratio) {
    a += z;
    b += orth;
    if (i % ratio == 0) {
      double scale = 1 / std::sqrt(ratio);
      step.advance_euler(path.state, a * scale, b * scale);
      a = b = 0;
    }
  }
};
} // namespace
int main(int argc, char **argv) try {
  if (argc != 10)
    throw std::invalid_argument(
        "Expected rate v0 kappa theta xi rho finest paths seed");
  Heston h{100,           read(argv[1]), 0,
           30. / 365,     read(argv[2]), read(argv[3]),
           read(argv[4]), read(argv[5]), read(argv[6])};
  unsigned fine = read<unsigned>(argv[7]), count = read<unsigned>(argv[8]);
  if ((fine != 336 && fine != 1344) || count < 2)
    throw std::invalid_argument("Invalid refinement");
  Normal rng(read<std::uint64_t>(argv[9]));
  std::vector<Level> levels;
  for (unsigned n : {21, 84, 336, 672, 1344})
    if (n <= fine)
      levels.emplace_back(h, n);
  std::vector<Moments> diff(8 * (levels.size() - 1));
  double discount = std::exp(-h.rate * h.years);
  for (unsigned p = 0; p < count; ++p) {
    for (auto &l : levels)
      l.path = Trajectory{{0, h.initial}};
    for (unsigned i = 1; i <= fine; ++i) {
      double z = rng.next(), orth = rng.next();
      for (auto &l : levels)
        l.update(z, orth, i, fine / l.n);
      if (i % (fine / 21) == 0)
        for (auto &l : levels)
          l.path.observe();
    }
    for (size_t j = 1; j < levels.size(); ++j)
      for (int m = 0; m < 8; ++m) {
        auto price = [&](size_t k) {
          return levels[k].path.pv(m & 4, m & 2, m & 1);
        };
        diff[8 * (j - 1) + m].add(discount * (price(j) - price(j - 1)));
      }
  }
  std::cout << std::setprecision(17)
            << "coarse,fine,side,right,leg,change,se,positive\n";
  for (size_t j = 1; j < levels.size(); ++j)
    for (int m = 0; m < 8; ++m) {
      auto e = diff[8 * (j - 1) + m].summary();
      std::cout << levels[j - 1].n << "," << levels[j].n << ","
                << (m & 4 ? "up" : "down") << "," << (m & 2 ? "call" : "put")
                << "," << (m & 1 ? "in" : "out") << "," << e.mean << "," << e.se
                << "," << e.positive << "\n";
    }
} catch (const std::exception &e) {
  std::cerr << e.what() << "\n";
  return 1;
}
