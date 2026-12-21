"""Check the native toolchain before running the test suite."""

import argparse
import shutil
import sys
from pathlib import Path


def check(built):
    missing = [tool for tool in ("cmake", "ctest", "c++") if not shutil.which(tool)]
    if missing:
        raise SystemExit(
            "BLOCKED: missing "
            + ", ".join(missing)
            + ". Install a C++ compiler and cmake>=3.20. See docs/release.md"
        )
    if built:
        folder = Path("scratch/build")
        suffix = ".dylib" if sys.platform == "darwin" else ".so"
        names = [
            "price",
            "paired",
            "calendar_hits",
            "pde",
            "heston",
            "path_risk",
            "coupled",
            "sensitivities",
            "libphysical" + suffix,
            "libfourier" + suffix,
        ]
        absent = [name for name in names if not (folder / name).is_file()]
        if absent:
            raise SystemExit(
                "BLOCKED: rebuild scratch/build before testing. Missing "
                + ", ".join(absent)
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--built", action="store_true")
    check(parser.parse_args().built)
