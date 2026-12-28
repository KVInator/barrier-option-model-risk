#include "core/sampling.hpp"

// Equal-budget independent streams. The dispersion of stream means and
// propagated within-stream error answer different diagnostic questions.
extern "C" int pool_streams_v1(const double *values, const double *errors,
                               size_t groups, size_t streams,
                               double *output) noexcept {
  if (!values || !errors || !groups || streams < 2 || !output)
    return 1;
  try {
    for (size_t i = 0; i < groups; ++i) {
      barrier::Moments means;
      double norm = 0;
      for (size_t j = 0; j < streams; ++j) {
        const double se = *errors++;
        if (!std::isfinite(se) || se < 0)
          return 1;
        means.add(*values++);
        norm = std::hypot(norm, se);
      }
      const auto estimate = means.summary();
      if (!std::isfinite(norm))
        return 1;
      *output++ = estimate.mean;
      *output++ = estimate.se;
      *output++ = norm / streams;
    }
  } catch (...) {
    return 1;
  }
  return 0;
}

// Archived price and Greek tables use slightly different normal quantiles.
extern "C" int half_widths_v1(const double *errors, const double *support,
                              size_t n, double critical, double *out) noexcept {
  if (!errors || !support || !out || !std::isfinite(critical) || critical <= 0)
    return 1;
  for (size_t i = 0; i < n; ++i) {
    const double count = support[i];
    if (!(count >= 0 && count <= 9007199254740992.0) ||
        std::floor(count) != count || !std::isfinite(errors[i]) ||
        errors[i] < 0)
      return 1;
    out[i] = barrier::half_width(errors[i], static_cast<std::uint64_t>(count),
                                 critical);
    if (std::isinf(out[i]))
      return 1;
  }
  return 0;
}
