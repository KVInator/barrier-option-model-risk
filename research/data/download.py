"""Validate provider files or restore an exact public snapshot."""

import argparse
import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from research.data.market import TENORS, digest, read_series

RAW = Path("scratch/raw")
COLUMNS = {
    "rates.csv": TENORS,
    "fred.csv": ["SP500"],
    "spx.csv": ["SPX"],
    "vix.csv": ["CLOSE"],
    "ohlc.zip": ["Open", "High", "Low", "Close"],
}


def request(url, file):
    subprocess.run(
        ["curl", "-fsSL", "--retry", "2", "--max-time", "90", url, "-o", file],
        check=True,
    )


def validate(path):
    fmt = "%m/%d/%Y" if path.name in ("vix.csv", "spx.csv") else "%Y-%m-%d"
    data = read_series(path, COLUMNS[path.name], fmt)
    if data.empty or data.count().min() == 0 or np.isinf(data.to_numpy()).any():
        raise ValueError("Empty or invalid observations")
    if path.name == "rates.csv" and (
        data.index.min() > pd.Timestamp("2013-01-01")
        or data.index.max() < pd.Timestamp("2023-12-29")
    ):
        raise ValueError("Treasury coverage incomplete")


def fetch(item):
    name, url = item
    target = RAW / name
    if target.exists():
        validate(target)
        return "cached"
    with TemporaryDirectory(dir=RAW) as tmp:
        file = Path(tmp) / name
        source = url
        try:
            request(url, file)
            validate(file)
        except (ValueError, KeyError, subprocess.CalledProcessError):
            if name != "rates.csv":
                raise
            frames = []
            for tenor in TENORS:
                part = Path(tmp) / tenor
                request(
                    "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + tenor, part
                )
                frames.append(read_series(part, [tenor]))
            rates = (
                pd.concat(frames, axis=1).sort_index().loc["2012-12-01":"2025-12-31"]
            )
            rates.to_csv(file, index_label="observation_date")
            validate(file)
            source = "FRED individual series joined by date"
        file.replace(target)
        return source


def restore(folder, expected):
    for name, sha in expected.items():
        path = folder / name
        if not path.is_file() or digest(path) != sha:
            raise ValueError(f"Invalid frozen source {name}")
        validate(path)
        if (RAW / name).exists() and digest(RAW / name) != sha:
            raise ValueError(
                f"Preserve existing {RAW / name} in another directory first"
            )
    for name in expected:
        if not (RAW / name).exists():
            with TemporaryDirectory(dir=RAW) as tmp:
                copy = Path(tmp) / name
                shutil.copyfile(folder / name, copy)
                if digest(copy) != expected[name]:
                    raise ValueError(name)
                copy.replace(RAW / name)


def write_report(report):
    payload = json.dumps(report, indent=2)
    (RAW / "sources.json").write_text(payload + "\n")
    print(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen", type=Path)
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    expected = json.loads(Path("evidence/data/summary.json").read_text())["inputs"]
    if args.frozen:
        restore(args.frozen, expected)
        report = {
            name: {
                "state": "frozen",
                "source": "verified local snapshot",
                "sha256": digest(RAW / name),
            }
            for name in expected
        }
        if any(report[k]["sha256"] != v for k, v in expected.items()):
            raise ValueError("Restored snapshot changed")
        write_report(report)
        return
    sources = json.loads(Path("research/config/sources.json").read_text())
    report = {}
    with ThreadPoolExecutor(5) as pool:
        jobs = {name: pool.submit(fetch, (name, url)) for name, url in sources.items()}
        for name, job in jobs.items():
            if job.exception():
                report[name] = {"state": "BLOCKED", "error": str(job.exception())}
            else:
                sha = digest(RAW / name)
                report[name] = {
                    "state": "frozen" if sha == expected[name] else "different",
                    "sha256": sha,
                    "source": job.result(),
                }
    write_report(report)
    if any(row["state"] == "BLOCKED" for row in report.values()):
        raise SystemExit(
            "Incomplete inputs. Retry or use --frozen with an audited raw directory."
        )


if __name__ == "__main__":
    main()
