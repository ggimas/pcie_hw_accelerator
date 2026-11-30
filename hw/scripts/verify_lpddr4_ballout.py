#!/usr/bin/env python3
"""Verify the committed LPDDR4 x16 ball map against the ISSI datasheet PDF.

Requires `pdftotext` (poppler-utils) and the vendored datasheet at
hw/vendor/lpddr4-issi.pdf.  The ball map itself (hw/lib/data/lpddr4_x16_ballout.csv)
is what gen_lpddr4.py consumes, so this is the independent check that the
symbol's ball assignments really follow the manufacturer table.

Exit status is non-zero on any mismatch.
"""

from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path


def extract(pdf: Path) -> dict[str, dict[int, str]]:
    out = subprocess.run(
        ["pdftotext", "-bbox-layout", "-f", "2", "-l", "2", str(pdf), "-"],
        check=True, capture_output=True, text=True,
    ).stdout
    words = [
        (float(a), float(b), float(c), float(d), e)
        for a, b, c, d, e in re.findall(
            r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>',
            out,
        )
    ]
    headers = sorted(
        (x0 + x1) / 2 for x0, y0, x1, y1, t in words
        if 110 < y0 < 115 and t.isdigit()
    )
    if len(headers) != 12:
        raise SystemExit(f"expected 12 column headers, found {len(headers)}")
    col_of = {i + 1: c for i, c in enumerate(headers)}

    row_labels = [
        (t, y0) for x0, y0, x1, y1, t in words
        if x0 < 105 and 120 < y0 < 700 and re.fullmatch(r"[A-Z]{1,2}", t)
    ]

    grid: dict[str, dict[int, list[tuple[float, str]]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for x0, y0, x1, y1, t in words:
        if x0 < 105 or (y1 - y0) > 13:
            continue
        label, ly = min(row_labels, key=lambda p: abs(p[1] - y0))
        if abs(ly - y0) > 15:
            continue
        cx = (x0 + x1) / 2
        col, dist = min(((c, abs(cx - c)) for c in col_of.values()), key=lambda p: p[1])
        if dist > 8:
            continue
        colname = next(k for k, v in col_of.items() if v == col)
        grid[label][colname].append((y0, t))

    result: dict[str, dict[int, str]] = {}
    for label, _ in row_labels:
        result[label] = {
            col: "".join(t for _, t in sorted(grid[label][col]))
            for col in range(1, 13)
            if grid[label][col]
        }
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, default=Path("hw/vendor/lpddr4-issi.pdf"))
    ap.add_argument("--csv", type=Path, default=Path("hw/lib/data/lpddr4_x16_ballout.csv"))
    args = ap.parse_args()

    pdf = args.pdf.resolve()
    csv_path = args.csv.resolve()
    if not pdf.exists():
        raise SystemExit(f"datasheet not found: {pdf}")
    if not csv_path.exists():
        raise SystemExit(f"ball map not found: {csv_path}")

    extracted = extract(pdf)

    with csv_path.open(newline="") as fh:
        reader = csv.DictReader(fh)
        committed = {row["ball"]: row["signal"] for row in reader}

    # Rebuild the committed map as row -> {col: signal}.
    rows: dict[str, dict[int, str]] = defaultdict(dict)
    for ball, signal in committed.items():
        m = re.fullmatch(r"([A-Z]+)(\d+)", ball)
        if not m:
            raise SystemExit(f"bad ball name in CSV: {ball}")
        rows[m.group(1)][int(m.group(2))] = signal

    bad = 0
    # Every populated row in the datasheet must agree.
    for row, cols in extracted.items():
        for col, signal in cols.items():
            ball = f"{row}{col}"
            if ball not in committed:
                print(f"MISSING in CSV: {ball} = {signal} (datasheet)")
                bad += 1
            elif committed[ball] != signal:
                print(f"MISMATCH {ball}: CSV={committed[ball]!r} datasheet={signal!r}")
                bad += 1
    # Nothing extra in the CSV.
    for ball, signal in committed.items():
        m = re.fullmatch(r"([A-Z]+)(\d+)", ball)
        row, col = m.group(1), int(m.group(2))
        if row in extracted and col in extracted[row]:
            continue
        # Empty rows (L, M) and empty columns (6, 7) must not appear.
        print(f"EXTRA in CSV: {ball} = {signal}")
        bad += 1

    if bad:
        raise SystemExit(f"{bad} discrepancy(ies) between CSV and datasheet")
    print(f"OK: {len(committed)} balls match the ISSI x16 table on page 2")


if __name__ == "__main__":
    main()
