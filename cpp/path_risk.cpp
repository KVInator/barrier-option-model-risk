// Stream pathwise linear combinations before estimating sampling uncertainty.
#include "arguments.hpp"
#include "heston.hpp"
#include <array>
#include <iomanip>
#include <iostream>
#include <tuple>

using namespace barrier;
namespace {
using Book = std::array<double, 24>;
struct Node {
  Heston model;
  double shift, scale, discount;
  HestonStep step;
  Normal rng;
  Book value{};
  Node(Heston h, double move, double factor, unsigned steps, uint64_t seed)
      : model(h), shift(move), scale(factor),
        discount(std::exp(-h.rate * h.years)),
        step(h, Scheme::MartingaleQE, steps), rng(seed) {}

  void price(double strike, unsigned obs, unsigned stride) {
    State state{0, model.initial};
    double spot = model.spot, low = spot, high = spot;
    for (unsigned j = 0; j < obs; ++j) {
      for (unsigned i = 0; i < stride; ++i) {
        if (model.xi == 0)
          step.advance(state, rng);
        else
          step.advance_aligned(state, rng);
      }
      spot = model.spot * std::exp(state.log_return);
      low = std::min(low, spot);
      high = std::max(high, spot);
    }
    unsigned k = 0;
    for (double d : {3., 5., 10.})
      for (bool up : {false, true}) {
        double level = (100 + (up ? d : -d)) * scale + shift;
        bool hit = up ? high >= level : low <= level;
        for (double sign : {1., -1.}) {
          double pv = discount * std::max(0., sign * (spot - strike));
          value[k++] = hit ? pv : 0;
          value[k++] = hit ? 0 : pv;
        }
      }
  }
};
struct Contrast {
  std::vector<std::pair<unsigned, double>> terms;
  std::array<Moments, 24> moments{};
  std::array<unsigned, 24> support{};
  void add(const std::vector<Node> &nodes) {
    for (unsigned k = 0; k < 24; ++k) {
      double result = 0;
      bool active = false;
      for (auto [i, w] : terms) {
        double v = nodes[i].value[k];
        active |= v > 0;
        result += w * v;
      }
      support[k] += active;
      moments[k].add(result);
    }
  }
};
} // namespace
int main(int argc, char **argv) try {
  if (argc != 6)
    throw std::invalid_argument("Expected strike obs steps paths seed");
  double strike = read(argv[1]);
  auto obs = read<unsigned>(argv[2]), steps = read<unsigned>(argv[3]),
       paths = read<unsigned>(argv[4]);
  auto seed = read<uint64_t>(argv[5]);
  if (!obs || !steps || steps % obs || paths < 2 ||
      !(strike > 0 && std::isfinite(strike)))
    throw std::invalid_argument("Invalid risk grid");
  unsigned n, m;
  if (!(std::cin >> n >> m) || !n || !m || n > 256 || m > 512)
    throw std::invalid_argument("Invalid dimensions");
  std::vector<Node> nodes;
  for (unsigned i = 0; i < n; ++i) {
    Heston h;
    double shift, scale;
    if (!(std::cin >> h.spot >> h.rate >> h.yield >> h.years >> h.initial >>
          h.kappa >> h.theta >> h.xi >> h.rho >> shift >> scale) ||
        scale <= 0 || 90 * scale + shift <= 0)
      throw std::invalid_argument("Invalid shock");
    nodes.emplace_back(h, shift, scale, steps, seed);
  }
  std::vector<Contrast> rows(m);
  for (auto &row : rows) {
    unsigned count;
    if (!(std::cin >> count) || !count || count > n)
      throw std::invalid_argument("Invalid stencil");
    while (count--) {
      unsigned i;
      double w;
      if (!(std::cin >> i >> w) || i >= n || !std::isfinite(w))
        throw std::invalid_argument("Invalid weight");
      row.terms.emplace_back(i, w);
    }
  }
  for (unsigned p = 0; p < paths; ++p) {
    for (auto &node : nodes)
      node.price(strike, obs, steps / obs);
    for (auto &row : rows)
      row.add(nodes);
  }
  std::cout << std::setprecision(17)
            << "index,distance,side,right,leg,value,se,support\n";
  for (unsigned i = 0; i < m; ++i)
    for (unsigned k = 0; k < 24; ++k) {
      auto v = rows[i].moments[k].summary();
      std::cout << i << ',' << std::array{3, 5, 10}[k / 8] << ','
                << (k & 4 ? "up" : "down") << ',' << (k & 2 ? "put" : "call")
                << ',' << (k & 1 ? "out" : "in") << ','
                << rows[i].moments[k].mean << ',' << v.se << ','
                << rows[i].support[k] << '\n';
    }
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}
