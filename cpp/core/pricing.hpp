#pragma once
#include <array>
#include <cstdint>
namespace barrier {
enum class Right { Call, Put };
enum class Side { Down, Up };
struct Market {
  double spot, rate, yield, volatility, years;
  void validate(double strike) const;
};
struct Barrier {
  Side side;
  double level;
  bool touched(double spot) const;
};
struct Split {
  double vanilla, in, out;
};
double vanilla(const Market &, double strike, Right);
Split continuous(const Market &, double strike, Right, Barrier);
struct Estimate {
  double mean, se;
  std::uint64_t positive;
};
struct Result {
  Right right;
  Barrier barrier;
  Estimate vanilla, in, out;
  std::uint64_t hits;
  double max_parity_error;
  Estimate bridge_in, bridge_out;
  double bridge_parity_error;
};
struct Grid {
  std::uint32_t steps;
  std::uint64_t paths, seed;
};
std::array<Result, 4> simulate(const Market &, double strike, double lower,
                               double upper, Grid);
} // namespace barrier
