// Stream pathwise linear combinations before estimating sampling uncertainty.
#include "core/arguments.hpp"
#include "core/observations.hpp"
#include "core/payoff.hpp"
#include "models/heston.hpp"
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
  Book value{}, vanilla{};
  std::array<bool, 24> live{};
  Node(Heston h, double move, double factor, unsigned steps, uint64_t seed)
      : model(h), shift(move), scale(factor),
        discount(std::exp(-h.rate * h.years)),
        step(h, Scheme::MartingaleQE, steps), rng(seed) {}

  void price(double strike, unsigned obs, unsigned stride) {
    State state{0, model.initial};
    double spot = model.spot;
    ObservedRange range(spot);
    for (unsigned j = 0; j < obs; ++j) {
      for (unsigned i = 0; i < stride; ++i) {
        if (model.xi == 0)
          step.advance(state, rng);
        else
          step.advance_aligned(state, rng);
      }
      spot = model.spot * std::exp(state.log_return);
      range.observe(spot);
    }
    const auto payoffs = discounted_payoffs(spot, strike, discount);
    unsigned k = 0;
    for (double d : {3., 5., 10.})
      for (bool up : {false, true}) {
        double level = (100 + (up ? d : -d)) * scale + shift;
        bool hit = range.touched(up ? Side::Up : Side::Down, level);
        for (double pv : payoffs) {
          vanilla[k] = vanilla[k + 1] = pv;
          live[k] = hit;
          live[k + 1] = !hit;
          value[k++] = hit ? pv : 0;
          value[k++] = hit ? 0 : pv;
        }
      }
  }
};
// Split each path around the mean activation across stencil nodes.
struct Diagnostic {
  unsigned switches{}, paid{}, strikes{}, nonzero{};
  double switching{}, absolute{}, largest{}, square{}, cube{}, fourth{};
  void add(double result, double component, bool changed, bool crossed) {
    switches += changed;
    paid += changed && component != 0;
    strikes += crossed;
    nonzero += result != 0;
    switching += component;
    absolute += std::abs(result);
    largest = std::max(largest, std::abs(result));
    double q = result * result;
    square += q;
    cube += q * result;
    fourth += q * q;
  }
  void write(double n, double mean) const {
    double a = square / n, b = cube / n, m = mean * mean, v = a - m;
    double skew =
        v > 0 ? (b - 3 * mean * a + 2 * m * mean) / std::pow(v, 1.5) : 0;
    double excess =
        v > 0
            ? (fourth / n - 4 * mean * b + 6 * m * a - 3 * m * m) / (v * v) - 3
            : 0;
    std::cout << ',' << switches << ',' << paid << ',' << strikes << ','
              << nonzero << ',' << switching / n << ',' << mean - switching / n
              << ',' << (absolute ? largest / absolute : 0) << ',' << skew
              << ',' << excess;
  }
};
struct Contrast {
  std::vector<std::pair<unsigned, double>> terms;
  std::array<Moments, 24> moments{};
  std::array<unsigned, 24> support{};
  std::array<Diagnostic, 24> diagnostics{};
  void add(const std::vector<Node> &nodes, bool audit) {
    for (unsigned k = 0; k < 24; ++k) {
      double result = 0;
      bool active = false;
      for (auto [i, w] : terms) {
        double v = nodes[i].value[k];
        active |= v > 0;
        result += w * v;
      }
      if (audit) {
        unsigned live = 0, itm = 0;
        double plain = 0;
        for (auto [i, w] : terms) {
          live += nodes[i].live[k];
          itm += nodes[i].vanilla[k] > 0;
          plain += w * nodes[i].vanilla[k];
        }
        bool changed = live && live < terms.size();
        diagnostics[k].add(result,
                           changed ? result - plain * live / terms.size() : 0,
                           changed, itm && itm < terms.size());
      }
      support[k] += active;
      moments[k].add(result);
    }
  }
};
} // namespace
int main(int argc, char **argv) try {
  bool audit = argc == 7 && std::string(argv[6]) == "audit";
  if (argc != 6 && !audit)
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
      row.add(nodes, audit);
  }
  std::cout << std::setprecision(17)
            << "index,distance,side,right,leg,value,se,support,half95";
  if (audit)
    std::cout << ",switches,paid_switches,strike_changes,nonzero,switch_value,"
                 "smooth_value,largest_share,skew,excess";
  std::cout << "\n";
  for (unsigned i = 0; i < m; ++i)
    for (unsigned k = 0; k < 24; ++k) {
      auto v = rows[i].moments[k].summary();
      std::cout << i << ',' << std::array{3, 5, 10}[k / 8] << ','
                << (k & 4 ? "up" : "down") << ',' << (k & 2 ? "put" : "call")
                << ',' << (k & 1 ? "out" : "in") << ','
                << rows[i].moments[k].mean << ',' << v.se << ','
                << rows[i].support[k] << ','
                << half_width(v.se, rows[i].support[k], 1.95996398454);
      if (audit)
        rows[i].diagnostics[k].write(paths, rows[i].moments[k].mean);
      std::cout << '\n';
    }
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}
