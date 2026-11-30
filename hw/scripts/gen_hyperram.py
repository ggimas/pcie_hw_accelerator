#!/usr/bin/env python3
"""Generate a project-local x16 HyperRAM symbol from the Infineon datasheet.

Ball assignment from the S80KS5122 datasheet (Rev. C, 2025-06-13),
Figure 33 "24-ball FBGA, 6 x 8 mm, 5 x 5 ball footprint, top view" and the
stock KiCad Package_BGA:BGA-24_6x8mm_Layout5x5_P1.0mm footprint.

Outputs
  hw/lib/data/hyperram_s80ks5122_ballout.csv
  hw/lib/pcie_local.kicad_symdir/HyperRAM_S80KS5122.kicad_sym

The land pattern is the stock KiCad BGA-24 (24 balls, 5x5, 1.0 mm pitch);
the script refuses to run unless its 24 pad names match the datasheet ball
map exactly.
"""

from __future__ import annotations

import argparse
import csv
from collections import OrderedDict
from pathlib import Path

from kicad_common import (
    esc,
    parse_sexpr,
    sexpr_all,
    sexpr_get,
    sexpr_text,
    symbol_property_block,
    uid,
    write_if_changed,
)

KICAD_STOCK = Path(
    "/tmp/opencode/kicad-app/squashfs-root/usr/share/kicad/footprints/"
    "Package_BGA.pretty/BGA-24_6x8mm_Layout5x5_P1.0mm.kicad_mod"
)

# Datasheet Figure 33 ballout (24 balls, 5x5 grid, A1 depopulated).
BALL_MAP = OrderedDict([
    ("A2", "RFU"),
    ("A3", "CS_n"),
    ("A4", "RESET_n"),
    ("A5", "RFU"),
    ("B1", "CK_n"),
    ("B2", "CK"),
    ("B3", "VSS"),
    ("B4", "VCC"),
    ("B5", "RFU"),
    ("C1", "VSSQ"),
    ("C2", "RFU"),
    ("C3", "RWDS"),
    ("C4", "DQ2"),
    ("C5", "RFU"),
    ("D1", "VCCQ"),
    ("D2", "DQ1"),
    ("D3", "DQ0"),
    ("D4", "DQ3"),
    ("D5", "DQ4"),
    ("E1", "DQ7"),
    ("E2", "DQ6"),
    ("E3", "VCCQ"),
    ("E4", "DQ5"),
    ("E5", "VSSQ"),
])

ROWS = ["A", "B", "C", "D", "E"]
COLS = [1, 2, 3, 4, 5]
POPULATED = set(BALL_MAP)


def natural_key(text: str):
    import re
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", text)]


def pin_type(name: str) -> str:
    if name in {"VCC", "VCCQ", "VSS", "VSSQ"}:
        return "power_in"
    if name in {"RFU"}:
        return "no_connect"
    if name.startswith("DQ"):
        return "bidirectional"
    if name in {"RWDS"}:
        return "bidirectional"
    return "input"


def classify(name: str) -> str:
    if name == "VCC":
        return "Power_VCC"
    if name == "VCCQ":
        return "Power_VCCQ"
    if name in {"VSS", "VSSQ"}:
        return "Ground"
    if name in {"RFU"}:
        return "NoConnect"
    if name.startswith("DQ"):
        return "Data"
    return "Control"


def unit_block(parent: str, unit: int, unit_name: str, pins: list[tuple[str, str]]) -> str:
    pins = sorted(pins, key=lambda p: (natural_key(p[1]), natural_key(p[0])))
    n_left = (len(pins) + 1) // 2
    left, right = pins[:n_left], pins[n_left:]
    per_side = max(len(left), len(right), 1)
    body_w = 25.4
    body_h = per_side * 2.54 + 5.08
    pin_len = 3.81
    top = (per_side - 1) * 2.54 / 2
    out: list[str] = []
    a = out.append
    a(f'\t\t(symbol "{parent}_{unit}_1"')
    a(f'\t\t\t(unit_name "{esc(unit_name)}")')
    a("\t\t\t(rectangle")
    a(f"\t\t\t\t(start {-body_w / 2:g} {-body_h / 2:g})")
    a(f"\t\t\t\t(end {body_w / 2:g} {body_h / 2:g})")
    a("\t\t\t\t(stroke (width 0.254) (type default))")
    a("\t\t\t\t(fill (type background))")
    a("\t\t\t)")
    for side, group in ((0, left), (1, right)):
        for i, (ball, name) in enumerate(group):
            y = top - i * 2.54
            if side == 0:
                x, angle = -body_w / 2 - pin_len, 0
            else:
                x, angle = body_w / 2 + pin_len, 180
            a(f"\t\t\t(pin {pin_type(name)} line")
            a(f"\t\t\t\t(at {x:g} {y:g} {angle})")
            a(f"\t\t\t\t(length {pin_len:g})")
            a(f'\t\t\t\t(name "{esc(name)}"')
            a("\t\t\t\t\t(effects (font (size 1.27 1.27)))")
            a("\t\t\t\t)")
            a(f'\t\t\t\t(number "{esc(ball)}"')
            a("\t\t\t\t\t(effects (font (size 1.27 1.27)))")
            a("\t\t\t\t)")
            a("\t\t\t)")
    a("\t\t)")
    return "\n".join(out)


def symbol(balls: "OrderedDict[str, str]") -> str:
    groups: "OrderedDict[str, list[tuple[str, str]]]" = OrderedDict()
    for ball, name in balls.items():
        groups.setdefault(classify(name), []).append((ball, name))

    ground = groups.pop("Ground", [])
    if ground:
        groups["Ground_1"] = ground[: len(ground) // 2]
        groups["Ground_2"] = ground[len(ground) // 2:]

    order = ["Data", "Control", "Power_VCC", "Power_VCCQ", "Ground_1", "Ground_2", "NoConnect"]
    ordered = [(k, groups[k]) for k in order if k in groups]
    for k, v in groups.items():
        if k not in order:
            ordered.append((k, v))

    out: list[str] = []
    a = out.append
    a('\t(symbol "HyperRAM_S80KS5122"')
    a("\t\t(pin_names (offset 1.016))")
    a("\t\t(exclude_from_sim no)")
    a("\t\t(in_bom yes)")
    a("\t\t(on_board yes)")
    a("\t\t(in_pos_files yes)")
    a("\t\t(duplicate_pin_numbers_are_jumpers no)")
    a(symbol_property_block("Reference", "U", 0, 0, justify="left"))
    a(symbol_property_block("Value", "S80KS5122", 0, -2.54))
    a(symbol_property_block("Footprint", "pcie_local:HyperRAM_S80KS5122_BGA-24", 0, 0, hide=True))
    a(symbol_property_block("Datasheet", "https://www.infineon.com/assets/row/public/documents/10/49/infineon-s80ks5122-1.8-v-512-mbit-hyperbus-interface-hyperram-self-refresh-dram-datasheet-en.pdf", 0, 0, hide=True))
    a(symbol_property_block("Description", "PROVISIONAL HyperRAM 512 Mb, 24-ball FBGA 6x8 mm, HyperBus interface. Ball map from Infineon S80KS5122 datasheet Rev. C.", 0, 0, hide=True))
    a(symbol_property_block("CAD_Status", "PROVISIONAL - datasheet-derived, verify against exact ordered part", 0, 0, hide=True))
    for i, (name, pins) in enumerate(ordered, start=1):
        a(unit_block("HyperRAM_S80KS5122", i, name, pins))
    a("\t)")
    return "\n".join(out)


def symbol_library(blocks: list[str]) -> str:
    return (
        "(kicad_symbol_lib\n"
        "\t(version 20251024)\n"
        '\t(generator "pcie_hw_accelerator/gen_hyperram.py")\n'
        '\t(generator_version "10.0")\n'
        + "\n".join(blocks)
        + "\n)\n"
    )


def footprint(source: Path) -> str:
    root = parse_sexpr(source.read_text())[0]
    root[1] = '"HyperRAM_S80KS5122_BGA-24"'
    descr = sexpr_get(root, "descr")
    descr[1] = (
        '"PROVISIONAL-LAND-PATTERN HyperRAM 512 Mb, 24-ball FBGA 6x8 mm, '
        '1.0 mm pitch. Copied from KiCad Package_BGA:BGA-24_6x8mm_Layout5x5_P1.0mm '
        '(CC-BY-SA 4.0) and checked against the Infineon S80KS5122 ballout on '
        '2026-11-30. Verify the exact ordered part before population."'
    )
    tags = sexpr_get(root, "tags")
    tags[1] = '"HyperRAM S80KS5122 BGA-24 provisional"'
    return sexpr_text([root])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, default=KICAD_STOCK)
    ap.add_argument("--libdir", type=Path, default=Path(__file__).resolve().parents[1] / "lib")
    args = ap.parse_args()

    balls = BALL_MAP

    # Validate against stock land pattern.
    stock = parse_sexpr(args.stock.read_text())[0]
    stock_pads = {p[1].strip('"') for p in sexpr_all(stock, "pad")}
    if set(balls) != stock_pads:
        missing = sorted(set(balls) - stock_pads, key=natural_key)
        extra = sorted(stock_pads - set(balls), key=natural_key)
        raise SystemExit(f"land pattern mismatch: missing={missing} extra={extra}")

    with (args.libdir / "data" / "hyperram_s80ks5122_ballout.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["ball", "signal"])
        w.writerows(balls.items())

    write_if_changed(
        args.libdir / "pcie_local.kicad_symdir" / "HyperRAM_S80KS5122.kicad_sym",
        symbol_library([symbol(balls)]),
    )
    write_if_changed(
        args.libdir / "pcie_local.pretty" / "HyperRAM_S80KS5122_BGA-24.kicad_mod",
        footprint(args.stock),
    )
    print(f"validated {len(balls)} balls against {len(stock_pads)} stock pads")


if __name__ == "__main__":
    main()
