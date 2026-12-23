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
};
struct Monitored {
  std::vector<BarrierRow> rows;
  double negative_fraction, zero_fraction;
};
// Each entry is a separate single barrier. Compare every schedule with the
// densest.
Monitored monitored(const Heston &, Scheme, Grid, double strike,
                    const std::vector<Barrier> &,
                    const std::vector<unsigned> &);
} // namespace barrier
