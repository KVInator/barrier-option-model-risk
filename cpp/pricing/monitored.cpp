#include "pricing/monitored.hpp"
#include "core/observations.hpp"
#include "core/payoff.hpp"
#include <limits>

namespace barrier {
namespace {
// Store the first scheduled observation, including entry at ordinal zero.
// A substep between closes never counts as a hit.
struct Passage {
  static constexpr auto never = std::numeric_limits<std::uint64_t>::max();
  std::uint64_t first = never, hits = 0;
  double sum = 0;

  void observe(unsigned ordinal, double value, Side side, double threshold) {
    if (first == never &&
        (side == Side::Down ? value <= threshold : value >= threshold)) {
      first = ordinal;
      ++hits;
      sum += ordinal;
    }
  }
  bool touched() const { return first != never; }
  double conditional_mean() const {
    return hits ? sum / hits : std::numeric_limits<double>::quiet_NaN();
  }
};

// All contracts in a batch use the same nested closes. Keep the evolution
// grid separate so refining a time step cannot add a monitoring date.
class ObservationSchedule {
  const std::vector<Barrier> &levels;
  std::vector<unsigned> periods;
  std::vector<double> thresholds;
  std::vector<ObservedRange> ranges;
  std::vector<Passage> passages;
  unsigned substeps;
  bool track_first;

public:
  ObservationSchedule(unsigned steps, double spot,
                      const std::vector<Barrier> &barriers,
                      const std::vector<unsigned> &counts, bool track)
      : levels(barriers), ranges(counts.size()), track_first(track) {
    unsigned previous = 1;
    for (auto n : counts) {
      if (!n || n % previous || steps % n ||
          (!periods.empty() && n == previous))
        throw std::invalid_argument(
            "Require increasing nested schedules dividing the simulation grid");
      periods.push_back(counts.back() / n);
      previous = n;
    }
    substeps = steps / counts.back();
    for (auto b : levels) {
      b.touched(spot);
      thresholds.push_back(std::log(b.level / spot));
    }
    if (levels.size() > passages.max_size() / counts.size() / 2)
      throw std::length_error("Too many barrier events");
    passages.resize(levels.size() * counts.size());
  }
  unsigned stride() const { return substeps; }
  const auto &events() const { return passages; }
  void reset() {
    std::fill(ranges.begin(), ranges.end(), ObservedRange{});
    if (!track_first)
      return;
    for (size_t s = 0; s < periods.size(); ++s)
      for (size_t l = 0; l < levels.size(); ++l) {
        auto &event = passages[s * levels.size() + l];
        event.first = Passage::never;
        event.observe(0, 0, levels[l].side, thresholds[l]);
      }
  }
  void observe(unsigned close, double value) {
    for (size_t s = 0; s < periods.size(); ++s) {
      if (close % periods[s])
        continue;
      // Only a new extreme can produce the first crossing after entry.
      const bool extreme = ranges[s].observe(value);
      if (!track_first || !extreme)
        continue;
      for (size_t l = 0; l < levels.size(); ++l)
        passages[s * levels.size() + l].observe(close / periods[s], value,
                                                levels[l].side, thresholds[l]);
    }
  }
  void finish() {
    if (track_first)
      return;
    for (size_t s = 0; s < periods.size(); ++s)
      for (size_t l = 0; l < levels.size(); ++l) {
        auto &event = passages[s * levels.size() + l];
        const bool hit = ranges[s].touched(levels[l].side, thresholds[l]);
        event.first = hit ? 0 : Passage::never;
        event.hits += hit;
      }
  }
};

struct Allocation {
  Moments in, out, lost, in_difference, out_difference;
  double parity = 0;
  void add(double value, double reference, bool hit, bool dense, bool paired) {
    if (hit && !dense)
      throw std::logic_error("Non-nested hits");
    const double active = hit ? value : 0, alive = hit ? 0 : value;
    in.add(active);
    out.add(alive);
    lost.add(dense ? alive : 0);
    if (paired) {
      in_difference.add(hit ? value - reference : 0);
      out_difference.add(hit ? 0 : value - reference);
    }
    parity = std::max(parity, std::abs(active + alive - value));
  }
};

struct StrikeBook {
  std::array<Moments, 2> vanilla{};
  std::vector<Allocation> legs;
  explicit StrikeBook(size_t events) : legs(2 * events) {}
};
} // namespace

std::vector<Monitored> monitored_batch(const Heston &h, Scheme scheme,
                                       Grid grid,
                                       const std::vector<double> &strikes,
                                       const std::vector<Barrier> &levels,
                                       const std::vector<unsigned> &schedules,
                                       bool first_touch) {
  HestonStep step(h, scheme, grid.steps);
  if (strikes.empty() || grid.paths < 2 || levels.empty() || schedules.empty())
    throw std::invalid_argument("Invalid monitored contract");
  for (double strike : strikes)
    if (!std::isfinite(strike) || strike <= 0)
      throw std::invalid_argument("Invalid strike");
  ObservationSchedule schedule(grid.steps, h.spot, levels, schedules,
                               first_touch);
  const auto size = levels.size();
  const auto &events = schedule.events();
  std::vector<StrikeBook> books(strikes.size(), StrikeBook(events.size()));
  Normal rng(grid.seed);
  const double discount = std::exp(-h.rate * h.years);
  double negatives = 0, zeros = 0;
  for (std::uint64_t i = 0; i < grid.paths; ++i) {
    State state{0, h.initial};
    schedule.reset();
    for (unsigned j = 0; j < schedules.back(); ++j) {
      for (unsigned sub = 0; sub < schedule.stride(); ++sub) {
        step.advance(state, rng);
        negatives += state.variance < 0;
        zeros += state.variance == 0;
      }
      schedule.observe(j + 1, state.log_return);
    }
    schedule.finish();
    const double terminal = h.spot * std::exp(state.log_return);
    std::array<double, 2> reference{};
    for (size_t k = 0; k < strikes.size(); ++k) {
      const auto pv = discounted_payoffs(terminal, strikes[k], discount);
      if (!k)
        reference = pv;
      auto &book = books[k];
      for (size_t r = 0; r < 2; ++r)
        book.vanilla[r].add(pv[r]);
      for (size_t e = 0; e < events.size(); ++e) {
        const bool dense = events[events.size() - size + e % size].touched();
        for (size_t r = 0; r < 2; ++r)
          book.legs[2 * e + r].add(pv[r], reference[r], events[e].touched(),
                                   dense, k != 0);
      }
    }
  }
  const double count = double(grid.paths) * grid.steps;
  std::vector<Monitored> result;
  for (const auto &book : books) {
    auto &study =
        result.emplace_back(Monitored{{}, negatives / count, zeros / count});
    for (size_t j = 0; j < book.legs.size(); ++j) {
      const auto &a = book.legs[j];
      const auto &event = events[j / 2];
      study.rows.push_back(
          {schedules[j / (2 * size)], j % 2 ? Right::Put : Right::Call,
           levels[(j / 2) % size], book.vanilla[j % 2].summary(),
           a.in.summary(), a.out.summary(), a.lost.summary(), event.hits,
           a.parity,
           first_touch ? event.conditional_mean()
                       : std::numeric_limits<double>::quiet_NaN(),
           a.in_difference.count ? a.in_difference.summary() : Estimate{},
           a.out_difference.count ? a.out_difference.summary() : Estimate{}});
    }
  }
  return result;
}

Monitored monitored(const Heston &h, Scheme scheme, Grid grid, double strike,
                    const std::vector<Barrier> &levels,
                    const std::vector<unsigned> &schedules) {
  auto batch = monitored_batch(h, scheme, grid, {strike}, levels, schedules);
  return std::move(batch.front());
}
} // namespace barrier
