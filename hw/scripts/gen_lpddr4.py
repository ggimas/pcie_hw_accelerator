#!/usr/bin/env python3
"""Generate the project-local x16 LPDDR4 symbol and land pattern.

The ball assignment is taken from the public ISSI IS43/46LQ16256A/AL and
IS43/46LQ32128A/AL datasheet (Rev. A2, 2021-06-03), section 1 "BALL
ASSIGNMENTS AND DESCRIPTIONS (for x16)", the 200-ball x16 MO-311 package.
The same 200-ball footprint is used by Alliance Memory AS4C256M16MD4A and
Micron MT53E256M16D1, but the exact ordered part is not frozen yet, so this
symbol is PROVISIONAL.

Outputs
  hw/lib/data/lpddr4_x16_ballout.csv                 (auditable ball map)
  hw/lib/pcie_local.kicad_symdir/LPDDR4_x16_IS43LQ16256A.kicad_sym
  hw/lib/pcie_local.pretty/LPDDR4_x16_BGA-200_10x14.5mm_MO-311.kicad_mod

The land pattern is a renamed copy of KiCad's stock
Package_BGA:BGA-200_10x14.5mm_Layout12x22_P0.8x0.65mm (CC-BY-SA 4.0, KiCad
library); the script refuses to run unless its 200 pad names match the
datasheet ball map exactly.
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
    "Package_BGA.pretty/BGA-200_10x14.5mm_Layout12x22_P0.8x0.65mm.kicad_mod"
)

ROWS = ["A", "B", "C", "D", "E", "F", "G", "H", "J", "K", "N", "P", "R", "T", "U", "V", "W", "Y", "AA", "AB"]
COLS = [1, 2, 3, 4, 5, 8, 9, 10, 11, 12]

# Datasheet section 1, x16 200-ball table.  Rows L and M and columns 6/7 are
# unpopulated (the package has 20 populated rows x 10 populated columns).
BALL_MAP_ROWS = {
    "A": ["DNU", "DNU", "VSS", "VDD2", "ZQ0", "NC", "VDD2", "VSS", "DNU", "DNU"],
    "B": ["DNU", "DQ0_A", "VDDQ", "DQ7_A", "VDDQ", "VDDQ", "DQ15_A", "VDDQ", "DQ8_A", "DNU"],
    "C": ["VSS", "DQ1_A", "DMI0_A", "DQ6_A", "VSS", "VSS", "DQ14_A", "DMI1_A", "DQ9_A", "VSS"],
    "D": ["VDDQ", "VSS", "DQS0_T_A", "VSS", "VDDQ", "VDDQ", "VSS", "DQS1_T_A", "VSS", "VDDQ"],
    "E": ["VSS", "DQ2_A", "DQS0_C_A", "DQ5_A", "VSS", "VSS", "DQ13_A", "DQS1_C_A", "DQ10_A", "VSS"],
    "F": ["VDD1", "DQ3_A", "VDDQ", "DQ4_A", "VDD2", "VDD2", "DQ12_A", "VDDQ", "DQ11_A", "VDD1"],
    "G": ["VSS", "ODT_CA_A", "VSS", "VDD1", "VSS", "VSS", "VDD1", "VSS", "NC", "VSS"],
    "H": ["VDD2", "CA0_A", "NC", "CS0_A", "VDD2", "VDD2", "CA2_A", "CA3_A", "CA4_A", "VDD2"],
    "J": ["VSS", "CA1_A", "VSS", "CKE0_A", "NC", "CK_t_A", "CK_c_A", "VSS", "CA5_A", "VSS"],
    "K": ["VDD2", "VSS", "VDD2", "VSS", "NC", "NC", "VSS", "VDD2", "VSS", "VDD2"],
    "N": ["VDD2", "VSS", "VDD2", "VSS", "NC", "NC", "VSS", "VDD2", "VSS", "VDD2"],
    "P": ["VSS", "NC", "VSS", "NC", "NC", "NC", "NC", "VSS", "NC", "VSS"],
    "R": ["VDD2", "NC", "NC", "NC", "VDD2", "VDD2", "NC", "NC", "NC", "VDD2"],
    "T": ["VSS", "NC", "VSS", "VDD1", "VSS", "VSS", "VDD1", "VSS", "RESET_N", "VSS"],
    "U": ["VDD1", "NC", "VDDQ", "NC", "VDD2", "VDD2", "NC", "VDDQ", "NC", "VDD1"],
    "V": ["VSS", "NC", "NC", "NC", "VSS", "VSS", "NC", "NC", "NC", "VSS"],
    "W": ["VDDQ", "VSS", "NC", "VSS", "VDDQ", "VDDQ", "VSS", "NC", "VSS", "VDDQ"],
    "Y": ["VSS", "NC", "NC", "NC", "VSS", "VSS", "NC", "NC", "NC", "VSS"],
    "AA": ["DNU", "NC", "VDDQ", "NC", "VDDQ", "VDDQ", "NC", "VDDQ", "NC", "DNU"],
    "AB": ["DNU", "DNU", "VSS", "VDD2", "VSS", "VSS", "VDD2", "VSS", "DNU", "DNU"],
}


def ballout() -> "OrderedDict[str, str]":
    out: "OrderedDict[str, str]" = OrderedDict()
    for row in ROWS:
        for col, name in zip(COLS, BALL_MAP_ROWS[row]):
            out[f"{row}{col}"] = name
    if len(out) != 200:
        raise SystemExit(f"ball map has {len(out)} balls, expected 200")
    return out


def natural_key(text: str):
    import re

    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", text)]


def pin_type(name: str) -> str:
    if name in {"VDD1", "VDD2", "VDDQ", "VSS"}:
        return "power_in"
    if name in {"NC", "DNU"}:
        return "no_connect"
    if name == "ZQ0":
        return "passive"
    if name in {"DQ_DUMMY"}:
        return "bidirectional"
    if name.startswith(("DQ", "DMI", "DQS")):
        return "bidirectional"
    return "input"


def classify(name: str) -> str:
    if name == "VDD1":
        return "Power_VDD1"
    if name == "VDD2":
        return "Power_VDD2"
    if name == "VDDQ":
        return "Power_VDDQ"
    if name == "VSS":
        return "Ground"
    if name in {"NC", "DNU"}:
        return "NoConnect"
    if name.startswith(("DQ", "DMI", "DQS")):
        return "Data_A"
    return "Control_A"


def unit_block(parent: str, unit: int, unit_name: str, pins: list[tuple[str, str]]) -> str:
    pins = sorted(pins, key=lambda p: (natural_key(p[1]), natural_key(p[0])))
    n_left = (len(pins) + 1) // 2
    left, right = pins[:n_left], pins[n_left:]
    per_side = max(len(left), len(right), 1)
    body_w = 43.18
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
        groups["Ground_2"] = ground[len(ground) // 2 :]

    order = ["Data_A", "Control_A", "Power_VDD1", "Power_VDD2", "Power_VDDQ",
             "Ground_1", "Ground_2", "NoConnect"]
    ordered = [(k, groups[k]) for k in order if k in groups]
    for k, v in groups.items():
        if k not in order:
            ordered.append((k, v))

    out: list[str] = []
    a = out.append
    a('\t(symbol "LPDDR4_x16_IS43LQ16256A"')
    a("\t\t(pin_names (offset 1.016))")
    a("\t\t(exclude_from_sim no)")
    a("\t\t(in_bom yes)")
    a("\t\t(on_board yes)")
    a("\t\t(in_pos_files yes)")
    a("\t\t(duplicate_pin_numbers_are_jumpers no)")
    a(symbol_property_block("Reference", "U", 0, 0, justify="left"))
    a(symbol_property_block("Value", "LPDDR4_x16", 0, -2.54))
    a(symbol_property_block("Footprint", "pcie_local:LPDDR4_x16_BGA-200_10x14.5mm_MO-311", 0, 0, hide=True))
    a(symbol_property_block("Datasheet", "https://www.issi.com/WW/pdf/43-46LQ16256A-32128A.pdf", 0, 0, hide=True))
    a(symbol_property_block("Description", "PROVISIONAL x16 LPDDR4, 200-ball MO-311, one 16-bit channel. Ball map from ISSI IS43/46LQ16256A/AL datasheet Rev. A2; exact ordered DRAM part not frozen.", 0, 0, hide=True))
    a(symbol_property_block("CAD_Status", "PROVISIONAL - datasheet-derived, verify exact part before fabrication", 0, 0, hide=True))
    for i, (name, pins) in enumerate(ordered, start=1):
        a(unit_block("LPDDR4_x16_IS43LQ16256A", i, name, pins))
    a("\t)")
    return "\n".join(out)


def symbol_library(blocks: list[str]) -> str:
    return (
        "(kicad_symbol_lib\n"
        "\t(version 20251024)\n"
        '\t(generator "pcie_hw_accelerator/gen_lpddr4.py")\n'
        '\t(generator_version "10.0")\n'
        + "\n".join(blocks)
        + "\n)\n"
    )


def footprint(source: Path) -> str:
    root = parse_sexpr(source.read_text())[0]
    if root[1].strip('"') != "BGA-200_10x14.5mm_Layout12x22_P0.8x0.65mm":
        raise SystemExit(f"unexpected stock footprint {root[1]}")
    root[1] = '"LPDDR4_x16_BGA-200_10x14.5mm_MO-311"'
    descr = sexpr_get(root, "descr")
    descr[1] = (
        '"PROVISIONAL-LAND-PATTERN x16 LPDDR4, 200-ball MO-311, 10 x 14.5 mm, '
        '0.80 x 0.65 mm pitch. Copied from KiCad Package_BGA:BGA-200_10x14.5mm_Layout12x22_P0.8x0.65mm '
        '(CC-BY-SA 4.0) and checked against the ISSI IS43/46LQ16256A/AL x16 ball map on 2026-11-30. '
        'Verify the exact ordered DRAM part before population or fabrication."'
    )
    tags = sexpr_get(root, "tags")
    tags[1] = '"LPDDR4 LPDDR4X BGA-200 MO-311 provisional"'
    return sexpr_text([root])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stock", type=Path, default=KICAD_STOCK)
    ap.add_argument("--libdir", type=Path, default=Path(__file__).resolve().parents[1] / "lib")
    args = ap.parse_args()

    balls = ballout()

    # The stock land pattern must cover exactly the datasheet's populated balls.
    stock = parse_sexpr(args.stock.read_text())[0]
    stock_pads = {p[1].strip('"') for p in sexpr_all(stock, "pad")}
    missing = sorted(set(balls) - stock_pads, key=natural_key)
    extra = sorted(stock_pads - set(balls), key=natural_key)
    if missing or extra:
        raise SystemExit(f"land pattern does not match ball map: missing={missing} extra={extra}")

    with (args.libdir / "data" / "lpddr4_x16_ballout.csv").open("w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["ball", "signal"])
        w.writerows(balls.items())

    write_if_changed(
        args.libdir / "pcie_local.kicad_symdir" / "LPDDR4_x16_IS43LQ16256A.kicad_sym",
        symbol_library([symbol(balls)]),
    )
    write_if_changed(
        args.libdir / "pcie_local.pretty" / "LPDDR4_x16_BGA-200_10x14.5mm_MO-311.kicad_mod",
        footprint(args.stock),
    )
    print(f"validated {len(balls)} balls against {len(stock_pads)} stock pads")


if __name__ == "__main__":
    main()
