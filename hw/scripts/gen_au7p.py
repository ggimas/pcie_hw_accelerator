#!/usr/bin/env python3
"""Generate project-local KiCad CAD for XCAU7P in SBVC484.

Input : AMD public ASCII/CSV package pinout (vendor/, not redistributed)
Output: hw/lib/pcie_local.pretty/XCAU7P_SBVC484.kicad_mod
        hw/lib/pcie_local.kicad_sym  (symbol XCAU7P_SBVC484)

Mechanical inputs, from UG575 v1.23 Figure 4-5 and Table 8-1:
  * SBVC484 is a 19 x 19 mm bare-die flip-chip BGA
  * 0.8 mm pitch, 22 x 22 rows/columns (JEDEC letters skip I/O/Q/S/X/Z)
  * 484 balls, 0.40 mm maximum PCB land diameter at 0.8 mm pitch

The generated files contain AMD pin names/ball numbers.  They are therefore
kept in the project-local library and are NOT committed to the public spec
repository.  Re-run this script after downloading AMD's public pinout archive.
"""

from __future__ import annotations

import argparse
import csv
import re
from collections import Counter, OrderedDict
from pathlib import Path

from kicad_common import (
    ROW_LETTERS,
    effects,
    esc,
    property_block,
    row_index,
    symbol_property_block,
    uid,
    write_if_changed,
)

BALL_RE = re.compile(r"^([A-Z]+)([0-9]+)$")
EXPECTED_PINS = 484
EXPECTED_ROWS = 22
EXPECTED_COLS = 22
PITCH_MM = 0.80
BODY_MM = 19.0
PAD_MM = 0.40


def parse_pinout(path: Path) -> list[dict[str, str]]:
    rows = list(csv.reader(path.open(newline="")))
    header_idx = None
    for i, row in enumerate(rows):
        if row and row[0] == "Pin" and len(row) >= 6:
            header_idx = i
            break
    if header_idx is None:
        raise SystemExit(f"no Pin header found in {path}")

    pins: list[dict[str, str]] = []
    for row in rows[header_idx + 1 :]:
        if len(row) < 6:
            continue
        ball = row[0].strip()
        name = row[1].strip()
        if not BALL_RE.match(ball) or not name:
            continue
        pins.append(
            {
                "ball": ball,
                "name": name,
                "mem": row[2].strip(),
                "bank": row[3].strip(),
                "io": row[4].strip(),
                "slr": row[5].strip(),
            }
        )

    if len(pins) != EXPECTED_PINS:
        raise SystemExit(f"expected {EXPECTED_PINS} pins, found {len(pins)}")
    if len({p["ball"] for p in pins}) != EXPECTED_PINS:
        raise SystemExit("duplicate ball numbers")
    return pins


def grid_coordinates(pins: list[dict[str, str]]) -> dict[str, tuple[float, float, int, int]]:
    """Return ball -> (x, y, row, column), A1 at top-left, y down is positive."""
    rows = sorted({BALL_RE.match(p["ball"]).group(1) for p in pins})
    cols = sorted({int(BALL_RE.match(p["ball"]).group(2)) for p in pins})
    if len(rows) != EXPECTED_ROWS or len(cols) != EXPECTED_COLS:
        raise SystemExit(f"unexpected grid {len(rows)} x {len(cols)}")
    x_mid = (EXPECTED_COLS - 1) / 2
    y_mid = (EXPECTED_ROWS - 1) / 2
    out: dict[str, tuple[float, float, int, int]] = {}
    for p in pins:
        m = BALL_RE.match(p["ball"])
        letter, col = m.group(1), int(m.group(2))
        r = row_index(letter)
        # KiCad screen coordinates: +y is down, so row A has negative y.
        x = (col - 1 - x_mid) * PITCH_MM
        y = (r - y_mid) * PITCH_MM
        out[p["ball"]] = (round(x, 4), round(y, 4), r, col - 1)
    return out


def footprint(pins: list[dict[str, str]], coords: dict[str, tuple[float, float, int, int]]) -> str:
    half = BODY_MM / 2
    silk = half - 0.11
    crt = half + 0.25
    lines: list[str] = []
    a = lines.append
    a('(footprint "XCAU7P_SBVC484"')
    a("\t(version 20260206)")
    a('\t(generator "pcie_hw_accelerator/gen_au7p.py")')
    a('\t(generator_version "10.0")')
    a('\t(layer "F.Cu")')
    a(
        '\t(descr "AMD XCAU7P SBVC484, 19x19 mm, 0.8 mm pitch, 22x22 grid, 484 balls. '
        'PROVISIONAL: generated from AMD public pinout; verify against UG575 Figure 4-5 before fabrication.")'
    )
    a('\t(tags "AMD Xilinx Artix UltraScale+ XCAU7P SBVC484 BGA-484")')
    a(property_block("Reference", "U", 0, -crt - 1.3, "F.SilkS", hide=False))
    a(property_block("Value", "XCAU7P_SBVC484", 0, crt + 1.3, "F.Fab", hide=False))
    a(property_block("Footprint", "pcie_local:XCAU7P_SBVC484", 0, 0, "F.Fab", hide=True))
    a(property_block("Datasheet", "https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/artix-ultrascale-plus.html", 0, 0, "F.Fab"))
    a(property_block("Description", "XCAU7P in SBVC484; project-local, provisional CAD", 0, 0, "F.Fab"))
    a("\t(attr smd)")
    a("\t(duplicate_pad_numbers_are_jumpers no)")

    # Fab body and pin-1 dot.
    for layer, inset, width in (("F.Fab", 0.0, 0.1), ("F.SilkS", 0.11, 0.12), ("F.CrtYd", -0.25, 0.05)):
        h = half - inset
        if layer == "F.CrtYd":
            h = crt
        a("\t(fp_rect")
        a(f"\t\t(start {-h:g} {-h:g})")
        a(f"\t\t(end {h:g} {h:g})")
        a(f"\t\t(stroke (width {width:g}) (type solid))")
        a(f'\t\t(layer "{layer}")')
        a("\t)")
    # Pin-1 marker: filled triangle on the top-left outside the silk box.
    a("\t(fp_poly")
    a("\t\t(pts")
    for x, y in ((-silk - 0.9, -silk), (-silk, -silk), (-silk, -silk - 0.9)):
        a(f"\t\t\t(xy {x:g} {y:g})")
    a("\t\t)")
    a("\t\t(stroke (width 0.1) (type solid))")
    a('\t\t(fill yes)')
    a('\t\t(layer "F.SilkS")')
    a("\t)")
    a("\t(fp_circle")
    a(f"\t\t(center {-half + 1.0:g} {-half + 1.0:g})")
    a(f"\t\t(end {-half + 0.5:g} {-half + 1.0:g})")
    a("\t\t(stroke (width 0.1) (type solid))")
    a('\t\t(fill yes)')
    a('\t\t(layer "F.Fab")')
    a("\t)")

    for p in sorted(pins, key=lambda z: z["ball"]):
        x, y, _, _ = coords[p["ball"]]
        a(f'\t(pad "{esc(p["ball"])}" smd circle')
        a(f"\t\t(at {x:g} {y:g})")
        a(f"\t\t(size {PAD_MM:g} {PAD_MM:g})")
        a("\t\t(property pad_prop_bga)")
        a('\t\t(layers "F.Cu" "F.Mask" "F.Paste")')
        a("\t)")
    a(")")
    return "\n".join(lines) + "\n"


def pin_type(name: str, io: str) -> str:
    if name == "GND" or name.startswith("GND") or name == "RSVDGND":
        return "power_in"
    if name.startswith(("VCC", "MGTAV", "MGTVCC", "VBATT")):
        return "power_in"
    if io == "CONFIG":
        return "passive"
    if io == "GTH":
        return "bidirectional"
    if io == "NA":
        return "passive"
    return "bidirectional"


def classify(p: dict[str, str]) -> str:
    n = p["name"]
    if n == "GND" or n.startswith("GND") or n == "RSVDGND":
        return "Ground"
    if n.startswith(("VCC", "MGTAV", "MGTVCC", "VBATT")):
        return "Power"
    if p["io"] == "GTH":
        return "GTH_124"
    if p["bank"] in {"65", "66", "84", "85", "86", "104", "105", "106"}:
        return f"Bank_{p['bank']}"
    return "Config"


def unit_block(parent: str, unit: int, name: str, pins: list[dict[str, str]]) -> str:
    # Split the pins between the left and right sides.
    pins = sorted(pins, key=lambda p: (p["name"], p["ball"]))
    n = len(pins)
    n_left = (n + 1) // 2
    left = pins[:n_left]
    right = pins[n_left:]
    per_side = max(len(left), len(right), 1)
    body_h = per_side * 2.54 + 5.08
    body_w = 38.1
    pin_len = 3.81
    top = (per_side - 1) * 2.54 / 2

    out: list[str] = []
    a = out.append
    a(f'\t\t(symbol "{parent}_{unit}_1"')
    a(f'\t\t\t(unit_name "{esc(name)}")')
    a("\t\t\t(rectangle")
    a(f"\t\t\t\t(start {-body_w / 2:g} {-body_h / 2:g})")
    a(f"\t\t\t\t(end {body_w / 2:g} {body_h / 2:g})")
    a("\t\t\t\t(stroke (width 0.254) (type default))")
    a("\t\t\t\t(fill (type background))")
    a("\t\t\t)")
    for side, group in ((0, left), (1, right)):
        for i, p in enumerate(group):
            y = top - i * 2.54
            if side == 0:
                x = -body_w / 2 - pin_len
                angle = 0
            else:
                x = body_w / 2 + pin_len
                angle = 180
            pt = pin_type(p["name"], p["io"])
            a(f"\t\t\t(pin {pt} line")
            a(f"\t\t\t\t(at {x:g} {y:g} {angle})")
            a(f"\t\t\t\t(length {pin_len:g})")
            a(f'\t\t\t\t(name "{esc(p["name"])}"')
            a("\t\t\t\t\t(effects (font (size 1.27 1.27)))")
            a("\t\t\t\t)")
            a(f'\t\t\t\t(number "{esc(p["ball"])}"')
            a("\t\t\t\t\t(effects (font (size 1.27 1.27)))")
            a("\t\t\t\t)")
            a("\t\t\t)")
    a("\t\t)")
    return "\n".join(out)


def symbol(pins: list[dict[str, str]]) -> str:
    groups: "OrderedDict[str, list[dict[str, str]]]" = OrderedDict()
    for p in pins:
        groups.setdefault(classify(p), []).append(p)

    # Split Ground into two units so no single unit is unreasonably tall.
    ground = groups.pop("Ground", [])
    if ground:
        groups["Ground_1"] = ground[: len(ground) // 2]
        groups["Ground_2"] = ground[len(ground) // 2 :]

    order = ["Config", "Bank_65", "Bank_66", "Bank_84", "Bank_85", "Bank_86",
             "Bank_104", "Bank_105", "Bank_106", "GTH_124", "Power", "Ground_1", "Ground_2"]
    ordered = [(k, groups[k]) for k in order if k in groups]
    for k in groups:
        if k not in order:
            ordered.append((k, groups[k]))

    out: list[str] = []
    a = out.append
    a('\t(symbol "XCAU7P_SBVC484"')
    a("\t\t(pin_names (offset 1.016))")
    a("\t\t(exclude_from_sim no)")
    a("\t\t(in_bom yes)")
    a("\t\t(on_board yes)")
    a("\t\t(in_pos_files yes)")
    a("\t\t(duplicate_pin_numbers_are_jumpers no)")
    a(symbol_property_block("Reference", "U", 0, 0, justify="left"))
    a(symbol_property_block("Value", "XCAU7P", 0, -2.54))
    a(symbol_property_block("Footprint", "pcie_local:XCAU7P_SBVC484", 0, 0, hide=True))
    a(symbol_property_block("Datasheet", "https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/artix-ultrascale-plus.html", 0, 0, hide=True))
    a(symbol_property_block("Description", "AMD Artix UltraScale+ XCAU7P in SBVC484. PROVISIONAL project-local CAD generated from AMD's public package pinout; verify before schematic/PCB freeze.", 0, 0, hide=True))
    a(symbol_property_block("CAD_Status", "PROVISIONAL - vendor-derived, not for fabrication", 0, 0, hide=True))
    a(symbol_property_block("Pinout_Source", "AMD usaall.zip xcau7psbvc484pkg.csv + UG575 v1.23", 0, 0, hide=True))
    for i, (name, group) in enumerate(ordered, start=1):
        a(unit_block("XCAU7P_SBVC484", i, name, group))
    a("\t)")
    return "\n".join(out)


def symbol_library(blocks: list[str]) -> str:
    return (
        "(kicad_symbol_lib\n"
        "\t(version 20251024)\n"
        '\t(generator "pcie_hw_accelerator/gen_au7p.py")\n'
        '\t(generator_version "10.0")\n'
        + "\n".join(blocks)
        + "\n)\n"
    )


def validate(pins: list[dict[str, str]], coords: dict[str, tuple[float, float, int, int]]) -> None:
    print("pin count:", len(pins))
    print("rows:", len({c[2] for c in coords.values()}), "cols:", len({c[3] for c in coords.values()}))
    print("banks:", dict(Counter(p["bank"] for p in pins)))
    print("io types:", dict(Counter(p["io"] for p in pins)))
    print("A1:", coords["A1"])
    print("AB22:", coords["AB22"])
    expected = {(round(-8.4 + 0.8 * c, 4), round(-8.4 + 0.8 * r, 4)) for r in range(22) for c in range(22)}
    actual = {(x, y) for x, y, _, _ in coords.values()}
    if actual != expected:
        raise SystemExit("ball grid does not match 22x22 at 0.8 mm pitch")
    for ball in ("A1", "A22", "AB1", "AB22"):
        if ball not in coords:
            raise SystemExit(f"missing corner ball {ball}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, required=True)
    ap.add_argument("--libdir", type=Path, default=Path(__file__).resolve().parents[1] / "lib")
    args = ap.parse_args()

    pins = parse_pinout(args.csv)
    coords = grid_coordinates(pins)
    validate(pins, coords)
    write_if_changed(args.libdir / "pcie_local.pretty" / "XCAU7P_SBVC484.kicad_mod", footprint(pins, coords))
    write_if_changed(
        args.libdir / "pcie_local.kicad_symdir" / "XCAU7P_SBVC484.kicad_sym",
        symbol_library([symbol(pins)]),
    )
    write_if_changed(
        args.libdir / "data" / "au7p_sbvc484_pin_report.json",
        __import__("json").dumps(
            {
                "source": "AMD usaall.zip: xcau7psbvc484pkg.csv (2025-07-22)",
                "mechanical": "UG575 v1.23 Figure 4-5/Table 8-1: 19x19 mm, 0.8 mm pitch, 22x22, 0.40 mm max land",
                "balls": len(pins),
                "grid": [22, 22],
                "a1": coords["A1"],
                "banks": dict(Counter(p["bank"] for p in pins)),
                "io_types": dict(Counter(p["io"] for p in pins)),
                "status": "PROVISIONAL - vendor-derived, not for fabrication",
            },
            indent=2,
        ) + "\n",
    )


if __name__ == "__main__":
    main()
