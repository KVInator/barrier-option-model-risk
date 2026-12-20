// Physical log paths for bounded events. No exponential moment is assumed.
#include "sampling.hpp"
#include <random>
#include <span>

namespace {
struct Shape {
  double df, gamma, delta, mean, sd;
  bool valid() const { return df > 2 && delta > 0 && sd > 0; }
};

class Innovations {
  barrier::Normal normal;
  std::mt19937_64 engine;
  std::gamma_distribution<double> chi;
  Shape law;

public:
  Innovations(Shape s, uint64_t seed)
      : normal(seed), engine(seed + 1), chi(s.df / 2, 2), law(s) {}
  double draw(int family) {
    double z = normal.next();
    if (family == 0)
      return z;
    if (family == 1)
      return z * std::sqrt((law.df - 2) / chi(engine));
    return (std::sinh((z - law.gamma) / law.delta) - law.mean) / law.sd;
  }
};
} // namespace

// Column layout: fixed Gaussian, Student, SU, then EWMA equivalents, then
// blocks.
extern "C" int physical(int paths, int horizon, uint64_t seed,
                        const double *parameters, const double *blocks,
                        int count, double *output) {
  if (paths < 1 || horizon < 1 || horizon > 252 || count < 1 || !parameters ||
      !blocks || !output)
    return 1;
  double drift = parameters[0], fixed = parameters[1], initial = parameters[2];
  if (!(fixed > 0 && initial > 0))
    return 1;
  std::mt19937_64 rng(seed);
  std::uniform_int_distribution<int> pick(0, count - 1);
  auto stride = static_cast<size_t>(paths) * horizon;
  for (int mode = 0; mode < 2; ++mode) {
    auto p = parameters + 3 + 5 * mode;
    Shape shape{p[0], p[1], p[2], p[3], p[4]};
    if (!shape.valid())
      return 1;
    for (int family = 0; family < 3; ++family) {
      Innovations gen(shape, seed + 2 + 2 * family);
      auto out = output + (3 * mode + family) * stride;
      for (int path = 0; path < paths; ++path) {
        double x = 0, v = initial * initial;
        for (int j = 0; j < horizon; ++j) {
          double noise = (mode ? std::sqrt(v) : fixed) * gen.draw(family);
          x += drift + noise;
          if (mode)
            v = .94 * v + .06 * noise * noise;
          if (!std::isfinite(x))
            return 2;
          *out++ = x;
        }
      }
    }
  }
  auto out = output + 6 * stride;
  for (int path = 0; path < paths; ++path) {
    double x = 0;
    const double *start = nullptr;
    for (int j = 0; j < horizon; ++j) {
      if (j % 5 == 0)
        start = blocks + 5 * pick(rng);
      x += start[j % 5];
      *out++ = x;
    }
  }
  return 0;
}
