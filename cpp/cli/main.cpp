#include "core/arguments.hpp"
#include "core/pricing.hpp"
#include <iomanip>
#include <iostream>
using namespace barrier;
int main(int argc, char **argv) try {
  if (argc != 12)
    throw std::invalid_argument(
        "price spot strike lower upper rate yield vol years steps paths seed");
  Market m{read(argv[1]), read(argv[5]), read(argv[6]), read(argv[7]),
           read(argv[8])};
  double strike = read(argv[2]);
  Grid g{read<std::uint32_t>(argv[9]), read<std::uint64_t>(argv[10]),
         read<std::uint64_t>(argv[11])};
  auto results = simulate(m, strike, read(argv[3]), read(argv[4]), g);
  std::cout << std::setprecision(17)
            << "right,side,leg,continuous,mc,se,positive,hits,parity_error,"
               "bridge,bridge_se,bridge_positive,bridge_parity_error\n";
  for (auto &row : results) {
    auto price = continuous(m, strike, row.right, row.barrier);
    auto emit = [&](const char *leg, double value, Estimate e,
                    Estimate bridge) {
      std::cout << (row.right == Right::Call ? "call" : "put") << ','
                << (row.barrier.side == Side::Down ? "down" : "up") << ','
                << leg << ',' << value << ',' << e.mean << ',' << e.se << ','
                << e.positive << ',' << row.hits << ',' << row.max_parity_error
                << ',' << bridge.mean << ',' << bridge.se << ','
                << bridge.positive << ',' << row.bridge_parity_error << '\n';
    };
    emit("vanilla", price.vanilla, row.vanilla, row.vanilla);
    emit("in", price.in, row.in, row.bridge_in);
    emit("out", price.out, row.out, row.bridge_out);
  }
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}
