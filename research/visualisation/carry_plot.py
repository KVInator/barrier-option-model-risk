"""Render an aggregate-only SVG without exposing individual option marks."""

from pathlib import Path

import pandas as pd


def render(folder: Path, period: str) -> None:
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 390" width="900" height="390">',
        '<rect width="900" height="390" fill="#f6f8fb"/>',
        '<g font-family="DejaVu Sans, sans-serif" font-size="15" fill="#19334d">',
        '<text x="30" y="40" font-size="23" font-weight="bold">Negative implied yields concentrate at short maturities</text>',
        f'<text x="30" y="70">SPX  •  {period}  •  Share of parity-screened expiry groups within each bucket</text>',
    ]
    for file, x, title in [
        ("maturity", 30, "Days to expiry"),
        ("vix", 480, "VIX on observation date"),
    ]:
        data = pd.read_csv(folder / f"{file}.csv")
        parts.append(f'<text x="{x}" y="112" font-weight="bold">{title}</text>')
        for i, row in data.iterrows():
            y = 145 + i * 35
            label = str(row[file]).replace("<=", "≤").replace(">", "&gt;")
            rate = row.negative_rate
            parts.extend(
                [
                    f'<text x="{x}" y="{y}">{label}</text>',
                    f'<rect x="{x + 86}" y="{y - 14}" width="240" height="16" fill="#dfe7ef"/>',
                    f'<rect x="{x + 86}" y="{y - 14}" width="{1200 * rate:.3f}" height="16" fill="#007c78"/>',
                    f'<text x="{x + 403}" y="{y}" text-anchor="end">{rate:.2%}</text>',
                ]
            )
    parts.append(
        '<text x="30" y="366" fill="#425973">Both scales run from 0 to 20%. VIX buckets are descriptive and do not control for maturity.</text></g></svg>'
    )
    (folder / "negative.svg").write_text("\n".join(parts) + "\n")
