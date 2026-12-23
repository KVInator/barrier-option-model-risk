"""Rebuild the fixed v0.8 validation study and optional listed-contract experiments."""

import argparse
import subprocess
import sys
from pathlib import Path

from research.validation.replicas import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", nargs="?", type=Path)
    parser.add_argument("--options", type=Path)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--mac", type=Path)
    args = parser.parse_args()
    if bool(args.panel) != bool(args.options) or args.workers < 1:
        parser.error("Supply panel and options together and use positive workers")

    def launch(name, *flags):
        print("Running", name, flush=True)
        subprocess.run(
            [sys.executable, "-B", "-m", "research." + name, *map(str, flags)],
            check=True,
        )

    marker = ROOT / "run.json"
    marker.unlink(missing_ok=True)
    launch("validation.replicas", "--workers", args.workers)
    launch("validation.mesh")
    launch("validation.coupled")
    launch("validation.platform_replay", *(["--mac", args.mac] if args.mac else []))
    launch("validation.shocks")
    launch("validation.carry_sensitivity")
    launch("validation.budget")
    launch("validation.gap_plot")
    if args.options:
        launch("pricing.contracts", args.panel, "--options", args.options, "--pilot")
        launch("pricing.contracts", args.panel, "--options", args.options)
    print(marker.read_text())


if __name__ == "__main__":
    main()
