// Simulate both monitoring schedules on a single partition of calendar time.
#include "core/arguments.hpp"
#include "models/heston.hpp"
#include <array>
#include <iomanip>
#include <iostream>
#include <map>
#include <span>

namespace {
struct Interval {
  barrier::HestonStep step;
  int mask;
};
std::vector<Interval> partition(barrier::Heston model, int days, int obs,
                                int subdivisions, std::span<char *> sessions) {
  if (days < 1 || days > 366 || obs < 1 || obs > 366 || subdivisions < 1 ||
      subdivisions > 64)
    throw std::invalid_argument("Invalid grid");
  // Integer ticks avoid testing floating-point dates for equality.
  std::map<int, int> marks;
  for (int j = 1; j <= obs; ++j)
    marks[j * days] = 1;
  int last = 0;
  for (auto arg : sessions) {
    int day = barrier::read<int>(arg);
    if (day <= last || day > days)
      throw std::invalid_argument("Unordered close");
    marks[day * obs] |= 2;
    last = day;
  }
  if (last != days)
    throw std::invalid_argument("Expiry must be a session");
  int previous = 0;
  std::vector<Interval> grid;
  for (auto [tick, mask] : marks) {
    model.years = (tick - previous) / (365.0 * obs);
    grid.push_back({{model, barrier::Scheme::MartingaleQE,
                     static_cast<unsigned>(subdivisions)},
                    mask});
    previous = tick;
  }
  return grid;
}
} // namespace
int main(int argc, char **argv) try {
  using namespace barrier;
  if (argc < 15)
    throw std::invalid_argument("Expected model, grid and close offsets");
  Heston h{1,
           read(argv[1]),
           read(argv[2]),
           1,
           read(argv[3]),
           read(argv[4]),
           read(argv[5]),
           read(argv[6]),
           read(argv[7])};
  const int subdivisions = read<int>(argv[10]), paths = read<int>(argv[11]);
  if (paths < 2)
    throw std::invalid_argument("Insufficient paths");
  Normal rng(read<uint64_t>(argv[12]));
  const double barrier_pct = read(argv[13]) / 100;
  if (!(barrier_pct > 0 && barrier_pct < 1))
    throw std::invalid_argument("Invalid distance");
  const auto grid =
      partition(h, read<int>(argv[8]), read<int>(argv[9]), subdivisions,
                {argv + 14, static_cast<size_t>(argc - 14)});
  const double lo = std::log1p(-barrier_pct), hi = std::log1p(barrier_pct);
  std::array<Moments, 2> shift{}, uniform{}, actual{};
  for (int i = 0; i < paths; ++i) {
    State state{0, h.initial};
    int hits[2]{};
    for (const auto &interval : grid) {
      for (int j = 0; j < subdivisions; ++j)
        interval.step.advance(state, rng);
      if (state.log_return <= lo)
        hits[0] |= interval.mask;
      if (state.log_return >= hi)
        hits[1] |= interval.mask;
    }
    for (int k = 0; k < 2; ++k) {
      int a = hits[k] & 1, b = hits[k] >> 1;
      uniform[k].add(a);
      actual[k].add(b);
      shift[k].add(b - a);
    }
  }
  std::cout << std::setprecision(17)
            << "side,uniform,actual,shift,paired_se,actual_se\n";
  for (int k = 0; k < 2; ++k)
    std::cout << (k ? "up" : "down") << ',' << uniform[k].mean << ','
              << actual[k].mean << ',' << shift[k].mean << ','
              << shift[k].summary().se << ',' << actual[k].summary().se << '\n';
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}
