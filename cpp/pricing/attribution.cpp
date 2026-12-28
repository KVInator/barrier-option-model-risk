#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>

namespace {
constexpr double missing = std::numeric_limits<double>::quiet_NaN();
bool probability(double value) { return value >= 0 && value <= 1; }
} // namespace

// Symmetric decomposition of discounted probability times conditional payoff.
// The two contributions split the interaction equally. Sparse rows retain
// total.
extern "C" int attribution_v1(const double *input, std::size_t rows,
                              double *output) noexcept {
  if (!input || !output)
    return 1;
  for (std::size_t i = 0; i < rows; ++i, input += 10, output += 7) {
    if (!std::all_of(input, input + 10,
                     [](double x) { return std::isfinite(x); }))
      return 1;
    const double out = input[0], h = input[1], b = input[2], spot = input[3],
                 paths = input[4], paid = input[5], days = input[6],
                 rate = input[7], heston = input[8], black = input[9];
    if ((out != 0 && out != 1) || !probability(h) || !probability(b) ||
        spot <= 0 || days <= 0 || paths < 2 || paths != std::floor(paths) ||
        paid < 0 || paid > paths || paid != std::floor(paid) || heston < 0 ||
        black < 0)
      return 1;
    const double ph = out ? 1 - h : h, pb = out ? 1 - b : b;
    output[0] = ph;
    output[1] = pb;
    output[2] = 100 * (heston - black) / spot;
    if (!std::isfinite(output[2]))
      return 1;
    if (ph * paths < 30 || pb * paths < 30 || paid < 30) {
      std::fill(output + 3, output + 7, missing);
      continue;
    }
    const double discount = std::exp(-rate * days / 365);
    const double mh = 100 * heston / spot / discount / ph;
    const double mb = 100 * black / spot / discount / pb;
    output[3] = mh;
    output[4] = mb;
    output[5] = discount * (ph - pb) * (mh + mb) / 2;
    output[6] = discount * (mh - mb) * (ph + pb) / 2;
    if (!std::all_of(output + 3, output + 7,
                     [](double x) { return std::isfinite(x); }))
      return 1;
  }
  return 0;
}
