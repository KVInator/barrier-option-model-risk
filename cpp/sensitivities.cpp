// Same-path central differences for fixed strike single barriers.
#include "arguments.hpp"
#include "heston.hpp"
#include <array>
#include <iomanip>
#include <iostream>
using namespace barrier;
namespace {
struct Path {
  double low = 0, high = 0, last = 0;
  double value(double spot, double level, bool up, bool call,
               bool knock_in) const {
    bool hit =
        up ? high >= std::log(level / spot) : low <= std::log(level / spot);
    return hit == knock_in
               ? std::max(0., (call ? 1 : -1) * (spot * std::exp(last) - 100))
               : 0.;
  }
};
struct Stencil {
  bool up, call, in;
  double distance, bump;
  Moments delta, gamma, relative, barrier;
  void add(const Path &path, double discount) {
    double level = 100 + (up ? distance : -distance), h = bump;
    auto pv = [&](double spot, double b) {
      return discount * path.value(spot, b, up, call, in);
    };
    double plus = pv(100 + h, level), minus = pv(100 - h, level);
    delta.add((plus - minus) / (2 * h));
    gamma.add((plus + minus - 2 * pv(100, level)) / (h * h));
    relative.add((pv(100 + h, level * (1 + h / 100)) -
                  pv(100 - h, level * (1 - h / 100))) /
                 (2 * h));
    barrier.add((pv(100, level + h) - pv(100, level - h)) / (2 * h));
  }
};
} // namespace
int main(int argc, char **argv) try {
  if (argc != 9)
    throw std::invalid_argument(
        "Expected rate v0 kappa theta xi rho paths seed");
  Heston h{100,           read(argv[1]), 0,
           30. / 365,     read(argv[2]), read(argv[3]),
           read(argv[4]), read(argv[5]), read(argv[6])};
  auto count = read<unsigned>(argv[7]);
  if (count < 2)
    throw std::invalid_argument("Insufficient paths");
  Normal rng(read<std::uint64_t>(argv[8]));
  HestonStep step(h, Scheme::MartingaleQE, 336);
  std::vector<Stencil> rows;
  for (bool up : {false, true})
    for (bool call : {false, true})
      for (bool in : {false, true})
        for (double dist : {3., 5., 10.})
          for (double bump : {.25, .5, 1.})
            rows.push_back({up, call, in, dist, bump, {}, {}, {}, {}});
  auto weekly = rows;
  double discount = std::exp(-h.rate * h.years);
  for (unsigned i = 0; i < count; ++i) {
    State state{0, h.initial};
    Path path, sparse;
    for (int j = 1; j <= 21; ++j) {
      for (int k = 0; k < 16; ++k)
        step.advance(state, rng);
      auto observe = [&](Path &p) {
        p.last = state.log_return;
        p.low = std::min(p.low, p.last);
        p.high = std::max(p.high, p.last);
      };
      observe(path);
      if (j % 3 == 0)
        observe(sparse);
    }
    for (auto &r : rows)
      r.add(path, discount);
    for (auto &r : weekly)
      r.add(sparse, discount);
  }
  std::cout << std::setprecision(17)
            << "obs,side,right,leg,distance,bump,delta,delta_se,gamma,gamma_se,"
               "relative,relative_se,barrier,barrier_se\n";
  for (auto book : {&weekly, &rows})
    for (auto &r : *book) {
      std::cout << (book == &weekly ? 7 : 21) << "," << (r.up ? "up" : "down")
                << "," << (r.call ? "call" : "put") << ","
                << (r.in ? "in" : "out") << "," << r.distance << "," << r.bump;
      for (auto m : {r.delta, r.gamma, r.relative, r.barrier})
        std::cout << "," << m.mean << "," << m.summary().se;
      std::cout << "\n";
    }
} catch (const std::exception &e) {
  std::cerr << e.what() << "\n";
  return 1;
}
