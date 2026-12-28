#pragma once
#include "models/heston.hpp"

namespace barrier {
struct BarrierRow {
  unsigned observations;
  Right right;
  Barrier barrier;
  Estimate vanilla, in, out, lost;
  std::uint64_t hits;
  double parity;
  double mean_first_touch;
  Estimate in_difference, out_difference;
};
struct Monitored {
  std::vector<BarrierRow> rows;
  double negative_fraction, zero_fraction;
};
// Differences are paired path by path against the first strike.
std::vector<Monitored> monitored_batch(const Heston &, Scheme, Grid,
                                       const std::vector<double> &strikes,
                                       const std::vector<Barrier> &,
                                       const std::vector<unsigned> &,
                                       bool first_touch = true);
// Each entry is a separate single barrier. Compare every schedule with the
// densest.
Monitored monitored(const Heston &, Scheme, Grid, double strike,
                    const std::vector<Barrier> &,
                    const std::vector<unsigned> &);
} // namespace barrier
