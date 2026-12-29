"""Connect the research notebook to published results or a fresh local run."""

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from research import BUILD
from research.data.market import digest

BINARY = BUILD / "price"
PANEL = Path("scratch/full/panel.csv")


@dataclass(frozen=True)
class Evidence:
    audit: Path
    quality: Path
    returns: Path
    finite: Path
    passage: Path
    pricing: Path
    convergence: Path
    heston: Path
    calibration: Path
    validation: Path
    risk: Path

    @property
    def robustness(self):
        return (
            Path("scratch/validation9")
            if self.audit == PANEL.parent
            else Path("evidence/validation/robustness")
        )

    @property
    def contracts(self):
        return (
            Path("scratch/contracts-pilot")
            if self.audit == PANEL.parent
            else Path("evidence/model_risk/contracts")
        )

    def verify(self):
        summary = record(self.audit, "summary")
        checks = record(self.quality, "diagnostics")["audit"]
        if checks["manifest"] != digest(Path("research/config/optionsdx.csv")) or any(
            summary.get(key) != value for key, value in checks.items()
        ):
            raise ValueError("Inconsistent option audit or archive manifest")
        panel = record(self.pricing)["panel"]
        for folder in (
            self.returns,
            self.finite,
            self.passage,
            self.convergence,
            self.heston,
            self.calibration,
            self.validation,
            self.risk,
        ):
            if record(folder)["panel_sha256"] != panel:
                raise ValueError(f"Different market panel in {folder}")
        if record(self.validation)["fits_sha256"] != digest(
            self.calibration / "fits.csv"
        ):
            raise ValueError("Different calibration in validation")
        source = (
            self.calibration / "fits.csv"
            if self.audit == PANEL.parent
            else self.validation / "snapshots.csv"
        )
        if record(self.risk)["fits_sha256"] != digest(source):
            raise ValueError("Different calibration in barrier study")
        if self.audit == PANEL.parent and digest(PANEL) != panel:
            raise ValueError("Market panel changed during reproduction")
        for name, fingerprint in record(self.robustness)["inputs"].items():
            if digest(Path("evidence/pricing/barriers") / name) != fingerprint:
                raise ValueError("Different baseline in robustness study")
        contracts = record(self.contracts)
        if contracts["panel"] != panel or contracts["source"] != digest(
            Path("research/config/optionsdx.csv")
        ):
            raise ValueError("Different market study inputs")
        return panel


def record(folder, name="run"):
    return json.loads((folder / f"{name}.json").read_text())


def prepare(mode, archive=None):
    if mode not in ("published", "interactive", "full"):
        raise ValueError("Choose published, interactive or full")
    if mode != "published" and not BINARY.is_file():
        raise FileNotFoundError("Build scratch/build/price as described in README.md")
    if mode != "full":
        base = Path("evidence")
        return Evidence(
            base / "data",
            base / "data",
            base / "distributions",
            base / "distributions/finite",
            base / "first_passage",
            base / "pricing",
            base / "pricing/convergence",
            base / "pricing/heston",
            base / "calibration",
            base / "validation",
            base / "pricing/barriers",
        )
    if not archive or not Path(archive).expanduser().is_dir():
        raise ValueError("Set archive to the OptionsDX monthly directory")
    for module, *args in [
        ("data.download",),
        ("data.audit", "--options", Path(archive).expanduser()),
        ("data.diagnose", PANEL.parent),
        ("distributions.study", PANEL),
        ("distributions.study", PANEL, "--finite-variance"),
        ("distributions.passage", PANEL),
        ("pricing.benchmark", PANEL),
        ("pricing.convergence", PANEL),
        ("pricing.heston", PANEL),
        ("calibration.calibrate", PANEL, "--options", Path(archive).expanduser()),
        ("calibration.validation", PANEL, "--options", Path(archive).expanduser()),
        (
            "pricing.model_risk",
            PANEL,
            "--fits",
            Path("scratch/calibration-snapshots/fits.csv"),
        ),
        ("validation.robustness", PANEL, "--options", Path(archive).expanduser()),
    ]:
        print(f"Running research.{module}", flush=True)
        subprocess.run(
            [sys.executable, "-B", "-m", f"research.{module}", *args],
            check=True,
            stdout=subprocess.DEVNULL,
        )
    return Evidence(
        PANEL.parent,
        Path("scratch/quality-full"),
        Path("scratch/study"),
        Path("scratch/finite-study"),
        Path("scratch/passage"),
        Path("scratch/pricing"),
        Path("scratch/convergence"),
        Path("scratch/heston"),
        Path("scratch/calibration-snapshots"),
        Path("scratch/validation-snapshots"),
        Path("scratch/barriers"),
    )


def experiment(case, steps, paths, seed):
    """Preserve the engine's distinct continuous and grid-monitored columns."""
    from research.pricing.benchmark import run_engine

    rows = [row for _, row in run_engine(BINARY, case, steps, paths, seed)]
    return pd.DataFrame(rows).set_index(["right", "side", "leg"]).apply(pd.to_numeric)


@dataclass(frozen=True)
class NotebookRun:
    """Apply scenario overrides to the single input cell in a disposable kernel."""

    mode: str = "published"
    volatility: float | None = None

    def overrides(self):
        if self.mode not in ("published", "interactive"):
            raise ValueError("Verification cannot launch the destructive full workflow")
        lines = [f"mode = {self.mode!r}"]
        if self.volatility is not None:
            from math import isfinite

            if (
                self.mode != "interactive"
                or not isfinite(self.volatility)
                or self.volatility <= 0
            ):
                raise ValueError(
                    "Volatility requires interactive mode and a finite positive value"
                )
            lines.append(f"contract['vol'] = {float(self.volatility)!r}")
        return "\n".join(lines)

    def execute(self, *, embedded=False):
        from research.preflight import check_dependencies

        check_dependencies()
        import nbformat
        from nbclient import NotebookClient

        path = Path("notebooks/barrier_option_model_risk.ipynb")
        book = nbformat.read(path, as_version=4)
        code = [cell for cell in book.cells if cell.cell_type == "code"]
        if not code[0].source.startswith('mode = "published"'):
            raise ValueError("Unexpected notebook defaults")
        if self.mode != "published" or self.volatility is not None:
            code[0].source += "\n" + self.overrides()
        for cell in code:
            cell.outputs = []
            cell.execution_count = None
        if embedded:
            from IPython.core.interactiveshell import InteractiveShell
            from IPython.utils.capture import capture_output

            shell = InteractiveShell.instance()
            for cell in code:
                with capture_output() as captured:
                    result = shell.run_cell(cell.source)
                result.raise_error()
            return [item.data for item in captured.outputs] or [captured.stdout]

        class ProjectClient(NotebookClient):
            def create_kernel_manager(self):
                manager = super().create_kernel_manager()
                # A user-installed python3 kernelspec may point at another environment.
                manager.kernel_spec.argv = [
                    sys.executable,
                    "-m",
                    "ipykernel_launcher",
                    "-f",
                    "{connection_file}",
                ]
                return manager

        client = ProjectClient(book, timeout=240, kernel_name="python3")
        try:
            client.execute()
        except (OSError, RuntimeError) as exc:
            raise SystemExit(
                f"Notebook execution failed with {sys.executable}: {exc}\n"
                "If local kernel sockets are restricted, retry with --embedded."
            ) from exc
        if any(cell.execution_count is None for cell in code):
            raise ValueError("Unexecuted notebook cell")
        return code[-1].outputs
