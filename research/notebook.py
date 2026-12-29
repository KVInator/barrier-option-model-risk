"""Read published cuts separately from new scenario runs and licensed replays."""

import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from tempfile import mkdtemp

import pandas as pd

from research import BUILD
from research.data.chains import Archive
from research.data.market import digest
from research.native import LIBRARY
from research.workbook import record


def selections(
    start: str,
    end: str,
    band: str,
    schedule: str,
    side: str,
    right: str,
    leg: str,
    distance: int,
):
    """Only condition on keys available together in the committed tables."""
    date.fromisoformat(start)
    date.fromisoformat(end)
    root = Path("evidence/model_risk/attribution")
    fits = pd.read_csv("evidence/population/points.csv")
    trajectory = fits[fits.scenario.eq("points") & fits.date.between(start, end)]
    regimes = pd.read_csv(root / "regime_grid.csv")
    grid = pd.read_csv(root / "contracts.csv")
    chosen = grid[
        (grid.schedule == schedule)
        & (grid.side == side)
        & (grid.right == right)
        & (grid.leg == leg)
    ]
    selected = regimes[(regimes.band == band) & (regimes.schedule == schedule)]
    if trajectory.empty:
        raise ValueError(
            "No calibration dates in range. Use YYYY-MM-DD within 2013–2023"
        )
    if selected.empty or chosen.empty or distance not in chosen.distance.values:
        raise ValueError(
            "Check VIX band, daily/weekly, side, right, leg and distance (3, 5 or 10)"
        )
    return {
        "fits": trajectory,
        "regime": selected,
        "contract": chosen,
        "selected": chosen[chosen.distance == distance],
    }


def fingerprint(config: dict) -> str:
    return hashlib.sha256(
        json.dumps(config, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def workspace(label: str) -> Path:
    parent = Path("scratch/notebook-runs")
    parent.mkdir(parents=True, exist_ok=True)
    return Path(mkdtemp(dir=parent, prefix=label + "-")).relative_to(Path.cwd())


def save(config: dict, tables: dict, figures: list[bytes]) -> Path:
    folder = workspace(config["mode"])
    for key, frame in tables.items():
        frame.to_csv(folder / (key + ".csv"), index=False)
    for index, image in enumerate(figures, 1):
        (folder / f"figure-{index:02}.png").write_bytes(image)
    meta = {
        "configuration": config,
        "sha256": fingerprint(config),
        "python": sys.version.split()[0],
        "inventory": digest(Path("research/config/evidence.json")),
        "library": digest(LIBRARY) if config["mode"] != "published" else None,
        "files": {p.name: digest(p) for p in sorted(folder.iterdir())},
    }
    (folder / "run.json").write_text(json.dumps(meta, indent=2) + "\n")
    return folder


def reproduce(panel, archive, budget, stages, workers):
    """Use a new workspace so rerunning a cell cannot erase earlier research."""
    allowed = ("calibration", "pricing", "probabilities")
    if (
        budget not in ("pilot", "full")
        or type(workers) is not int
        or not 1 <= workers <= 8
    ):
        raise ValueError("Choose pilot or full and 1 to 8 workers")
    if (
        not stages
        or tuple(s for s in allowed if s in stages) != stages
        or ("probabilities" in stages and "pricing" not in stages)
    ):
        raise ValueError(
            "Select ordered stages. Probabilities require pricing in this run"
        )
    if not archive or not Path(archive).expanduser().is_dir():
        raise ValueError("Set archive to the licensed OptionsDX directory")
    panel = Path(panel).expanduser().resolve()
    if (
        not panel.is_file()
        or digest(panel) != record(Path("evidence/population"))["panel"]
    ):
        raise ValueError("Provide the audited panel.csv with its original fingerprint")
    options = Path(archive).expanduser().resolve()
    pilot = budget == "pilot"
    source = Archive(options)
    for name in source.select(pilot):
        if digest(options / name) != source.expected.loc[name, "frozen_sha256"]:
            raise ValueError(f"Changed archive file {name}")
    from research.preflight import check

    check(True)
    root = workspace(budget)
    print("Local reproduction workspace", root, flush=True)
    for name in (Path("research"), Path("evidence"), BUILD):
        target = root / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.symlink_to(name.resolve(), target_is_directory=True)
    args = ["--options", str(options), "--workers", str(workers)]
    if pilot:
        args.append("--pilot")
    commands = {
        "calibration": ("calibration.history", *args),
        "pricing": ("pricing.historical_barriers", *args),
        "probabilities": ("monitoring.probabilities", budget),
    }
    suffix = "-pilot" if pilot else ""
    folders = {
        "calibration": "history" + suffix,
        "pricing": "repricing" + suffix,
        "probabilities": "probability-" + budget,
    }
    reports = {}
    for stage in stages:
        module, *extra = commands[stage]
        print("Running", stage, flush=True)
        log = root / (stage + ".log")
        with log.open("w") as stream:
            proc = subprocess.run(
                [sys.executable, "-B", "-m", "research." + module, str(panel), *extra],
                cwd=root,
                check=False,
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
        if proc.returncode:
            raise RuntimeError(f"{stage} failed. See {log}")
        folder = root / "scratch" / folders[stage]
        info = record(folder)
        if stage == "calibration":
            from research.calibration.fit_review import compare_history

            info["review"] = compare_history(folder, pilot, panel, options) or "PASS"
        if stage == "pricing":
            if (
                info["core"] != (1920 if pilot else 128160)
                or info["max_parity"] != 0
                or not info["max_decomposition_error"] < 1e-10
            ):
                raise ValueError(f"Check pricing population and identities in {folder}")
            reports["fresh_prices"] = pd.read_csv(folder / "core.csv")
        if stage == "probabilities":
            if (
                info["dates"] != (40 if pilot else 2649)
                or info["priced"] != 8 * 6 * info["dates"]
            ):
                raise ValueError(f"Check probability alignment in {folder}")
            reports["fresh_measures"] = pd.read_csv(folder / "measures.csv")
        reports[stage] = pd.DataFrame(
            [
                {
                    k: v
                    for k, v in info.items()
                    if isinstance(v, (int, float)) or k == "review"
                }
            ]
        )
    return reports


def scenario_snapshot(case, alternative, tables):
    """Store only the plotted scenario results, never the full path matrix."""
    from dataclasses import asdict

    return (
        json.dumps(
            {
                "case": asdict(case),
                "alternative": alternative,
                "tables": {
                    key: frame.to_dict("split") for key, frame in tables.items()
                },
            },
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    )


def published_scenario():
    from research.risk.scenario import Scenario

    data = record(Path("evidence/pricing"), "scenario")
    fields = data["case"]
    for key in ("custom", "refinements"):
        fields[key] = tuple(fields[key])
    return (
        Scenario(**fields),
        data["alternative"],
        {k: pd.DataFrame(**v) for k, v in data["tables"].items()},
    )
