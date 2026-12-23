#include "core/arguments.hpp"
#include "pricing/monitored.hpp"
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
  const auto scheme =
      name == "fte" ? Scheme::FullTruncation : Scheme::MartingaleQE;
  const std::string_view flag(argv[14]);
  if (flag == "--barriers" || flag == "--dense" || flag == "--five" ||
      flag.starts_with("--obs=")) {
    std::vector<unsigned> schedules{1, 7, 21};
    if (flag == "--dense")
      schedules = {1, 7, 21, 84, 336};
    if (flag == "--five")
      schedules = {5};
    if (flag.starts_with("--obs="))
      schedules = {read<unsigned>(flag.substr(6))};
    if (argc < 17)
      throw std::invalid_argument(
          "Supply strike and barrier distances in percent");
    std::vector<Barrier> levels;
    for (int i = 16; i < argc; ++i) {
      const double d = read(argv[i]) / 100;
      if (!(d > 0 && d < 1))
        throw std::invalid_argument("Invalid barrier distance");
      levels.push_back({Side::Down, h.spot * (1 - d)});
      levels.push_back({Side::Up, h.spot * (1 + d)});
    }
    auto study = monitored(h, scheme, grid, read(argv[15]), levels, schedules);
    std::cout << std::setprecision(17)
              << "obs,right,side,level,leg,mc,se,positive,hits,vanilla,vanilla_"
                 "se,loss,loss_se,loss_positive,parity,negative,zero\n";
    for (auto &r : study.rows) {
      auto print = [&](const char *leg, Estimate e) {
        std::cout << r.observations << ','
                  << (r.right == Right::Call ? "call" : "put") << ','
                  << (r.barrier.side == Side::Down ? "down" : "up") << ','
                  << r.barrier.level << ',' << leg << ',' << e.mean << ','
                  << e.se << ',' << e.positive << ',' << r.hits << ','
                  << r.vanilla.mean << ',' << r.vanilla.se << ',' << r.lost.mean
                  << ',' << r.lost.se << ',' << r.lost.positive << ','
                  << r.parity << ',' << study.negative_fraction << ','
                  << study.zero_fraction << '\n';
      };
      print("in", r.in);
      print("out", r.out);
    }
    return 0;
  }
  std::vector<double> strikes;
  for (int i = 14; i < argc; ++i)
    strikes.push_back(read(argv[i]));
  auto result = simulate(h, scheme, grid, strikes);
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
