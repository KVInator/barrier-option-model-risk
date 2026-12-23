#pragma once
#include "core/sampling.hpp"
#include <vector>

namespace barrier {
enum class Scheme { FullTruncation, MartingaleQE };
struct Heston {
  double spot, rate, yield, years, initial, kappa, theta, xi, rho;
  void validate() const;
  double mean_variance() const;
  bool feller() const;
};
struct State {
  double log_return, variance;
};
class HestonStep {
  Heston model;
  Scheme scheme;
  double dt, carry, independent, decay_loss, variance_factor;
  void euler(State &, Normal &) const;
  void quadratic_exponential(State &, Normal &, bool aligned = false) const;

public:
  HestonStep(Heston, Scheme, unsigned steps);
  void advance_euler(State &, double z, double orthogonal) const;
  void advance_aligned(State &, Normal &) const;
  void advance(State &, Normal &) const;
};
struct VanillaPair {
  double strike;
  Estimate call, put;
};
struct Simulation {
  std::vector<VanillaPair> prices;
  Estimate discounted_spot, terminal_variance;
  double negative_fraction, zero_fraction;
};
Simulation simulate(const Heston &, Scheme, Grid,
                    const std::vector<double> &strikes);
} // namespace barrier
