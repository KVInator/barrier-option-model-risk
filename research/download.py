"""Cache unmodified public inputs for the market audit."""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

RAW = Path("scratch/raw")


def fetch(item: tuple[str, str]) -> None:
    name, url = item
    target = RAW / name
    if target.exists():
        return
    with TemporaryDirectory(dir=RAW) as tmp:
        file = Path(tmp) / name
        subprocess.run(
            ["curl", "-fsSL", "--retry", "2", "--max-time", "90", url, "-o", file],
            check=True,
        )
        if not file.read_bytes().startswith(
            b"PK" if name.endswith(".zip") else (b"DATE,", b"observation_date,")
        ):
            raise ValueError(f"Unexpected response for {name}")
        file.replace(target)


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        list(
            pool.map(fetch, json.loads(Path("config/sources.json").read_text()).items())
        )
