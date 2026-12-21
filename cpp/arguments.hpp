#pragma once
#include <charconv>
#include <cmath>
#include <stdexcept>
#include <string>
#include <string_view>
namespace barrier {
template <class T = double> T read(std::string_view s) {
  T v{};
  auto end = s.data() + s.size();
  auto result = std::from_chars(s.data(), end, v);
  if (result.ec != std::errc{} || result.ptr != end)
    throw std::invalid_argument("Invalid numeric argument");
  return v;
}
template <> inline double read<double>(std::string_view s) {
  size_t used = 0;
  double value = std::stod(std::string(s), &used);
  if (used != s.size() || !std::isfinite(value))
    throw std::invalid_argument("Invalid number");
  return value;
}
} // namespace barrier
