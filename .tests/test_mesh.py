import subprocess
import unittest
from pathlib import Path

from research.pricing.reference import Case, analytical, quadrature
from research.validation.mesh import CONTROL, MESHES, solve


@unittest.skipUnless(Path("scratch/build/pde").is_file(), "Build the PDE benchmark")
class MeshTests(unittest.TestCase):
    def test_constant_controls(self):
        c = Case(100, 100, 95, 105, 0.03, 0, 0.2, 30)
        plain = analytical(c)
        results = {}
        for n in [0, 21]:
            results[n] = solve(0.03, CONTROL, n, MESHES["medium"])
            ref = quadrature(c, n, 192, plain) if n else plain
            for (s, r), value in results[n].items():
                self.assertAlmostEqual(value, ref[r, s, "out"], delta=0.005)
        for k in results[0]:
            self.assertLess(results[0][k], results[21][k])

    def test_incompatible_grid(self):
        with self.assertRaises(subprocess.CalledProcessError):
            solve(0.03, CONTROL, 13, MESHES["medium"])
