"""Deterministic SVG output for the Matplotlib studies."""

from pathlib import Path

from matplotlib.figure import Figure


def save_svg(figure: Figure, path: Path) -> None:
    """Omit the creation date and normalise line endings for evidence comparisons."""
    figure.savefig(path, metadata={"Date": None})
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("".join(line.rstrip() + "\n" for line in lines), encoding="utf-8")
