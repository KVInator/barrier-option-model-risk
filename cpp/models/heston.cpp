#include "models/heston.hpp"
#include "core/payoff.hpp"
#include <algorithm>

namespace barrier {
void Heston::validate() const {
  for (double x : {spot, rate, yield, years, initial, kappa, theta, xi, rho})
    if (!std::isfinite(x))
      throw std::invalid_argument("Nonfinite Heston input");
  if (spot <= 0 || years <= 0 || initial < 0 || kappa <= 0 || theta <= 0 ||
      xi < 0 || std::abs(rho) > 1)
    throw std::invalid_argument("Invalid Heston domain");
}
bool Heston::feller() const { return 2 * kappa * theta >= xi * xi; }
double Heston::mean_variance() const {
  return initial + (theta - initial) * (-std::expm1(-kappa * years));
}
HestonStep::HestonStep(Heston h, Scheme s, unsigned steps)
    : model(h), scheme(s) {
  h.validate();
  if (!steps)
    throw std::invalid_argument("Empty time grid");
  dt = h.years / steps;
  carry = (h.rate - h.yield) * dt;
  independent = std::sqrt(1 - h.rho * h.rho);
  decay_loss = -std::expm1(-h.kappa * dt);
  variance_factor = h.xi * h.xi * decay_loss / h.kappa;
}
void HestonStep::euler(State &state, Normal &rng) const {
  const double z = rng.next(), orthogonal = rng.next();
  advance_euler(state, z, orthogonal);
}
void HestonStep::advance_euler(State &state, double z,
                               double orthogonal) const {
  if (scheme != Scheme::FullTruncation || model.xi == 0)
    throw std::invalid_argument("Require stochastic Euler dynamics");
  const double v = std::max(state.variance, 0.), scale = std::sqrt(v * dt);
  state.log_return +=
      carry - .5 * v * dt + scale * (model.rho * z + independent * orthogonal);
  // Retain the raw update. Only the coefficients use its positive part.
  state.variance += model.kappa * (model.theta - v) * dt + model.xi * scale * z;
  if (!std::isfinite(state.variance) || !std::isfinite(state.log_return))
    throw std::overflow_error("Invalid coupled state");
}
void HestonStep::quadratic_exponential(State &state, Normal &rng,
                                       bool aligned) const {
  const double v = state.variance;
  const double residual = v * (1 - decay_loss);
  const double mean = residual + model.theta * decay_loss;
  const double variance =
      variance_factor * (residual + .5 * model.theta * decay_loss);
  const double psi = variance / (mean * mean);
  if (!(psi > 0 && std::isfinite(psi)))
    throw std::domain_error("Degenerate QE moments");
  const double loading = model.rho / model.xi;
  const double k2 = loading + .5 * dt * (model.kappa * loading - .5);
  const double k4 = .5 * dt * independent * independent;
  const double A = k2 + .5 * k4;
  double next, log_mgf;
  // Reserve both transition inputs so switching QE branches preserves coupling.
  const double z = aligned ? rng.next() : 0;
  const double uniform = aligned ? rng.uniform() : 0;
  if (psi <= 1.5) {
    const double t = 2 / psi, b2 = t - 1 + std::sqrt(t * (t - 1)),
                 a = mean / (1 + b2);
    const double denom = 1 - 2 * A * a;
    if (!(denom > 0))
      throw std::domain_error("QE quadratic moment diverges");
    const double y = std::sqrt(b2) + (aligned ? z : rng.next());
    next = a * y * y;
    log_mgf = A * a * b2 / denom - .5 * std::log1p(-2 * A * a);
  } else {
    const double mass = (psi - 1) / (psi + 1), beta = (1 - mass) / mean;
    if (!(beta > A))
      throw std::domain_error("QE exponential moment diverges");
    const double u = aligned ? uniform : rng.uniform();
    next = u <= mass ? 0 : (std::log1p(-mass) - std::log1p(-u)) / beta;
    log_mgf = std::log1p((1 - mass) * A / (beta - A));
  }
  // Integrate the independent normal first, then normalize the variance MGF.
  state.log_return += carry - .5 * k4 * v + k2 * next - log_mgf +
                      std::sqrt(k4 * (v + next)) * rng.next();
  state.variance = next;
}
void HestonStep::advance_aligned(State &s, Normal &rng) const {
  if (model.xi == 0 || scheme != Scheme::MartingaleQE)
    throw std::invalid_argument("Expected stochastic QE");
  quadratic_exponential(s, rng, true);
  if (!std::isfinite(s.variance) || !std::isfinite(s.log_return))
    throw std::overflow_error("Invalid coupled QE state");
}
void HestonStep::advance(State &state, Normal &rng) const {
  if (model.xi == 0) {
    const double offset = state.variance - model.theta;
    const double integral =
        model.theta * dt + offset * decay_loss / model.kappa;
    state.log_return +=
        carry - .5 * integral + std::sqrt(integral) * rng.next();
    state.variance -= offset * decay_loss;
  } else if (scheme == Scheme::FullTruncation)
    euler(state, rng);
  else
    quadratic_exponential(state, rng);
  if (!std::isfinite(state.variance) || !std::isfinite(state.log_return))
    throw std::overflow_error("Nonfinite Heston state");
}
Simulation simulate(const Heston &h, Scheme scheme, Grid grid,
                    const std::vector<double> &strikes) {
  HestonStep step(h, scheme, grid.steps);
  if (grid.paths < 2 || strikes.empty())
    throw std::invalid_argument("Insufficient paths or strikes");
  for (auto k : strikes)
    if (!std::isfinite(k) || k <= 0)
      throw std::invalid_argument("Invalid strike");
  Normal rng(grid.seed);
  std::vector<Moments> calls(strikes.size()), puts(strikes.size());
  Moments spot, variance;
  double negative = 0, zero = 0;
  const double discount = std::exp(-h.rate * h.years);
  for (std::uint64_t i = 0; i < grid.paths; ++i) {
    State state{0, h.initial};
    for (unsigned j = 0; j < grid.steps; ++j) {
      step.advance(state, rng);
      negative += state.variance < 0;
      zero += state.variance == 0;
    }
    const double terminal = h.spot * std::exp(state.log_return);
    spot.add(discount * terminal);
    variance.add(state.variance);
    for (size_t j = 0; j < strikes.size(); ++j) {
      const auto pv = discounted_payoffs(terminal, strikes[j], discount);
      calls[j].add(pv[0]);
      puts[j].add(pv[1]);
    }
  }
  const double count = double(grid.paths) * grid.steps;
  Simulation result{
      {}, spot.summary(), variance.summary(), negative / count, zero / count};
  for (size_t j = 0; j < strikes.size(); ++j)
    result.prices.push_back(
        {strikes[j], calls[j].summary(), puts[j].summary()});
  return result;
}
} // namespace barrier
