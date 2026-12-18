#include "arguments.hpp"
#include "heston.hpp"
#include <iomanip>
#include <iostream>
using namespace barrier;
int main(int argc, char **argv) try {
  if (argc < 15)
    throw std::invalid_argument("heston fte|qem spot rate yield years v0 kappa "
                                "theta xi rho steps paths seed strikes...");
  const std::string_view name(argv[1]);
  if (name != "fte" && name != "qem")
    throw std::invalid_argument("Expected fte or qem");
  Heston h{read(argv[2]), read(argv[3]), read(argv[4]),
           read(argv[5]), read(argv[6]), read(argv[7]),
           read(argv[8]), read(argv[9]), read(argv[10])};
  Grid grid{read<unsigned>(argv[11]), read<std::uint64_t>(argv[12]),
            read<std::uint64_t>(argv[13])};
  std::vector<double> strikes;
  for (int i = 14; i < argc; ++i)
    strikes.push_back(read(argv[i]));
  auto result =
      simulate(h, name == "fte" ? Scheme::FullTruncation : Scheme::MartingaleQE,
               grid, strikes);
  std::cout << std::setprecision(17)
            << "strike,right,mc,se,positive,discounted_spot,spot_se,terminal_v,"
               "v_se,negative,zero,feller\n";
  for (auto &pair : result.prices) {
    auto emit = [&](const char *right, Estimate e) {
      std::cout << pair.strike << ',' << right << ',' << e.mean << ',' << e.se
                << ',' << e.positive << ',' << result.discounted_spot.mean
                << ',' << result.discounted_spot.se << ','
                << result.terminal_variance.mean << ','
                << result.terminal_variance.se << ','
                << result.negative_fraction << ',' << result.zero_fraction
                << ',' << h.feller() << '\n';
    };
    emit("call", pair.call);
    emit("put", pair.put);
  }
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}
