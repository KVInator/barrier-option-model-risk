#include "core/arguments.hpp"
#include "models/heston.hpp"
#include "core/observations.hpp"
#include <array>
#include <iomanip>
#include <iostream>

namespace barrier {
struct Difference {
  Moments change, reference;
  unsigned switches{}, paid{}, paid_switches{};
  void add(bool a, bool b, double x, double y) {
    double old_value = a ? x : 0, new_value = b ? y : 0;
    switches += a != b;
    paid += new_value > 0;
    paid_switches += (old_value > 0) != (new_value > 0);
    reference.add(old_value);
    change.add(new_value - old_value);
  }
};

void compare(Heston a, Heston b, unsigned months, double distance,
             unsigned budget, unsigned seed) {
  if ((months != 1 && months != 2) || !(distance > 0 && distance < 100) ||
      (budget != 65536 && budget != 262144))
    throw std::invalid_argument("Invalid paired design");
  unsigned steps = 84 * months;
  HestonStep left(a, Scheme::MartingaleQE, steps),
      right(b, Scheme::MartingaleQE, steps);
  Normal first(seed), second(seed);
  const double discount = 100 * std::exp(-a.rate * a.years);
  const double wall[] = {std::log1p(-distance / 100),
                         std::log1p(distance / 100)};
  std::array<Difference, 24> book{};
  std::cout << std::setprecision(17)
            << "paths,schedule,side,right,leg,reference,delta,se,switches,paid_"
               "switches,old_paid,new_paid\n";
  for (unsigned i = 1; i <= budget; ++i) {
    State x{0, a.initial}, y{0, b.initial};
    ObservedRange old_range[3], new_range[3];
    for (unsigned j = 1; j <= steps; ++j) {
      left.advance_aligned(x, first);
      right.advance_aligned(y, second);
      for (int s = 0; s < 3; ++s)
        if (j % (s == 0 ? 4 : s == 1 ? 12 : steps) == 0) {
          old_range[s].observe(x.log_return);
          new_range[s].observe(y.log_return);
        }
    }
    const double u = discount * std::expm1(x.log_return),
                 v = discount * std::expm1(y.log_return);
    if (!std::isfinite(u) || !std::isfinite(v))
      throw std::overflow_error("Nonfinite terminal");
    for (unsigned k = 0; k < book.size(); ++k) {
      unsigned s = k / 8, up = (k / 4) % 2, put = (k / 2) % 2, out = k % 2;
      auto side = up ? Side::Up : Side::Down;
      auto &row = book[k];
      row.add(old_range[s].touched(side, wall[up]) != out,
              new_range[s].touched(side, wall[up]) != out,
              std::max(put ? -u : u, 0.), std::max(put ? -v : v, 0.));
      if (i == 16384 || i == 65536 || i == 262144) {
        auto d = row.change.summary();
        std::cout << i << ","
                  << (s == 0   ? 21 * months
                      : s == 1 ? 7 * months
                               : 1)
                  << (up ? ",up" : ",down") << (put ? ",put" : ",call")
                  << (out ? ",out" : ",in") << ',' << row.reference.mean << ','
                  << d.mean << ',' << d.se << ',' << row.switches << ','
                  << row.paid_switches << ',' << row.reference.positive << ','
                  << row.paid << '\n';
      }
    }
  }
}
} // namespace barrier
int main(int argc, char **argv) try {
  using barrier::read;
  if (argc != 16)
    throw std::invalid_argument(
        "Expected months distance budget seed rate and two Heston vectors");
  auto m = read<unsigned>(argv[1]);
  auto model = [&](int j) {
    return barrier::Heston{100,
                           read(argv[5]),
                           0,
                           30. * m / 365,
                           read(argv[j]),
                           read(argv[j + 1]),
                           read(argv[j + 2]),
                           read(argv[j + 3]),
                           read(argv[j + 4])};
  };
  barrier::compare(model(6), model(11), m, read(argv[2]),
                   read<unsigned>(argv[3]), read<unsigned>(argv[4]));
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}
