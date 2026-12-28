"""Check Python dependencies and the native toolchain before running the test suite."""

import argparse
import shutil
import sys
from importlib import import_module, metadata
from pathlib import Path

from research import BUILD


def check_dependencies():
    """Report every failing direct pin before starting a research run."""
    problems = []
    requirements = Path(__file__).resolve().parents[1] / "requirements.txt"
    for line in requirements.read_text().splitlines():
        pin = line.partition("#")[0].strip()
        if not pin:
            continue
        package, expected = pin.split("==")
        try:
            actual = metadata.version(package)
        except metadata.PackageNotFoundError:
            problems.append(f"{pin} is missing")
            continue
        if actual != expected:
            problems.append(f"{pin} required, found {actual}")
            continue
        try:
            import_module(package.replace("-", "_"))
        except Exception as exc:
            problems.append(f"{pin} failed to import ({exc})")
    if problems:
        raise SystemExit(
            f"BLOCKED in {sys.executable}\n  "
            + "\n  ".join(problems)
            + "\nRun python -m pip install -r requirements.txt in this environment."
        )


def check(built):
    missing = [tool for tool in ("cmake", "ctest", "c++") if not shutil.which(tool)]
    if missing:
        raise SystemExit(
            "BLOCKED: missing "
            + ", ".join(missing)
            + ". Install a C++ compiler and cmake>=3.20. See docs/reproduction.md"
        )
    check_dependencies()
    if built:
        folder = BUILD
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
            "libbarrier_native" + suffix,
            "libfourier" + suffix,
        ]
        absent = [name for name in names if not (folder / name).is_file()]
        if absent:
            raise SystemExit(
                "BLOCKED: rebuild scratch/build before testing. Missing "
                + ", ".join(absent)
            )
        from research.native import verify_library

        try:
            verify_library()
        except (OSError, AttributeError) as exc:
            raise SystemExit(
                f"BLOCKED: rebuild the native interface in {folder}. {exc}"
            ) from exc


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--built", action="store_true")
    check(parser.parse_args().built)
