#include "monitored.hpp"
namespace barrier {
namespace {
struct Range {
  double low = 0, high = 0;
  void add(double x) {
    low = std::min(low, x);
    high = std::max(high, x);
  }
  bool crossed(const Barrier &b, double threshold) const {
    return b.side == Side::Down ? low <= threshold : high >= threshold;
  }
};
struct Allocation {
  Moments in, out, lost;
  std::uint64_t hits = 0;
  double parity = 0;
  void add(double value, bool hit, bool dense) {
    if (hit && !dense)
      throw std::logic_error("Non-nested hits");
    const double active = hit ? value : 0, alive = hit ? 0 : value;
    hits += hit;
    in.add(active);
    out.add(alive);
    lost.add(dense ? alive : 0);
    parity = std::max(parity, std::abs(active + alive - value));
  }
};
} // namespace
Monitored monitored(const Heston &h, Scheme scheme, Grid grid, double strike,
                    const std::vector<Barrier> &levels,
                    const std::vector<unsigned> &schedules) {
  HestonStep step(h, scheme, grid.steps);
  if (!std::isfinite(strike) || strike <= 0 || grid.paths < 2 ||
      levels.empty() || schedules.empty())
    throw std::invalid_argument("Invalid monitored contract");
  std::vector<unsigned> stride;
  unsigned previous = 1;
  for (auto n : schedules) {
    if (!n || n % previous || grid.steps % n ||
        (!stride.empty() && n == previous))
      throw std::invalid_argument(
          "Require increasing nested schedules dividing the simulation grid");
    stride.push_back(grid.steps / n);
    previous = n;
  }
  std::vector<double> thresholds;
  for (auto b : levels) {
    b.touched(h.spot);
    thresholds.push_back(std::log(b.level / h.spot));
  }
  const auto size = levels.size();
  std::vector<Allocation> book(2 * size * schedules.size());
  std::vector<Range> observed(schedules.size());
  Moments vanilla[2];
  Normal rng(grid.seed);
  const double discount = std::exp(-h.rate * h.years);
  double negatives = 0, zeros = 0;
  for (std::uint64_t i = 0; i < grid.paths; ++i) {
    State state{0, h.initial};
    std::fill(observed.begin(), observed.end(), Range{});
    for (unsigned j = 0; j < schedules.back(); ++j) {
      for (unsigned sub = 0; sub < stride.back(); ++sub) {
        step.advance(state, rng);
        negatives += state.variance < 0;
        zeros += state.variance == 0;
      }
      for (size_t s = 0; s < observed.size(); ++s)
        if ((j + 1) % (schedules.back() / schedules[s]) == 0)
          observed[s].add(state.log_return);
    }
    const double difference = h.spot * std::exp(state.log_return) - strike;
    const double pv[] = {discount * std::max(difference, 0.),
                         discount * std::max(-difference, 0.)};
    for (int r = 0; r < 2; ++r)
      vanilla[r].add(pv[r]);
    for (size_t l = 0; l < size; ++l) {
      bool dense = observed.back().crossed(levels[l], thresholds[l]);
      for (size_t s = 0; s < observed.size(); ++s) {
        const bool hit = observed[s].crossed(levels[l], thresholds[l]);
        for (int r = 0; r < 2; ++r)
          book[2 * (s * size + l) + r].add(pv[r], hit, dense);
      }
    }
  }
  const double count = double(grid.paths) * grid.steps;
  Monitored result{{}, negatives / count, zeros / count};
  for (size_t j = 0; j < book.size(); ++j) {
    const auto &a = book[j];
    result.rows.push_back(
        {schedules[j / (2 * size)], j % 2 ? Right::Put : Right::Call,
         levels[(j / 2) % size], vanilla[j % 2].summary(), a.in.summary(),
         a.out.summary(), a.lost.summary(), a.hits, a.parity});
  }
  return result;
}
} // namespace barrier
