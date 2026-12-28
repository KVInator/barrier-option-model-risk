#include "core/sampling.hpp"

// Terms follow (+h,-h), (+h,-h,0), or (--,-+,+-,++) for the mixed partial.
extern "C" int central_weights_v1(unsigned order, double h, double k,
                                  double *out, size_t n) noexcept {
  if (!out || !(h > 0) || !std::isfinite(h))
    return 1;
  if (order == 1 && n == 2) {
    out[0] = 0.5 / h;
    out[1] = -out[0];
  } else if (order == 2 && n == 3) {
    out[0] = out[1] = 1 / (h * h);
    out[2] = -2 * out[0];
  } else if (order == 2 && n == 4 && k > 0 && std::isfinite(k)) {
    out[0] = out[3] = 1 / (4 * h * k);
    out[1] = out[2] = -out[0];
  } else
    return 1;
  return std::all_of(out, out + n,
                     [](double v) { return std::isfinite(v) && v != 0; })
             ? 0
             : 1;
}
