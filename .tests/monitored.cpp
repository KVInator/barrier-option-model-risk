#include "pricing/monitored.hpp"
#include <stdexcept>
using namespace barrier;
void require(bool ok) {
  if (!ok)
    throw std::runtime_error("Barrier invariant failed");
}
int main() {
  Heston h{100, .03, .01, 1, .04, 2, .04, 0, -.7};
  Grid g{21, 32768, 43};
  std::vector<Barrier> barriers{{Side::Down, 95}, {Side::Up, 105}};
  auto constant = monitored(h, Scheme::MartingaleQE, g, 100, barriers, {21});
  auto gbm = simulate(Market{100, .03, .01, .2, 1}, 100, 95, 105, g);
  for (int i = 0; i < 4; ++i) {
    const auto &a = constant.rows[i];
    const auto &b = gbm[2 * (i % 2) + i / 2];
    require(a.hits == b.hits && std::abs(a.out.mean - b.out.mean) < 1e-10 &&
            std::abs(a.in.mean - b.in.mean) < 1e-10);
  }
  h.xi = .8;
  for (auto scheme : {Scheme::FullTruncation, Scheme::MartingaleQE}) {
    auto r = monitored(h, scheme, {84, 8192, 22}, 100, barriers, {1, 7, 21});
    require(r.rows.size() == 12);
    for (size_t j = 0; j < 12; ++j) {
      auto &a = r.rows[j];
      require(a.parity == 0 &&
              std::abs(a.in.mean + a.out.mean - a.vanilla.mean) < 1e-10);
      require(std::abs(a.out.mean - r.rows[8 + j % 4].out.mean - a.lost.mean) <
              1e-10);
      if (j >= 4)
        require(a.hits >= r.rows[j - 4].hits);
    }
    require(r.rows[0].in.mean == 0 && r.rows[3].in.mean == 0);
    auto touched =
        monitored(h, scheme, g, 100, {{Side::Up, 100}, {Side::Down, 100}}, {1});
    for (auto &a : touched.rows)
      require(a.hits == g.paths && a.out.mean == 0);
  }
  try {
    monitored(h, Scheme::MartingaleQE, g, 100, barriers, {5, 21});
    return 1;
  } catch (const std::invalid_argument &) {
  }
}
