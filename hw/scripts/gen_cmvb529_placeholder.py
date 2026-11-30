#!/usr/bin/env python3
"""Generate a deliberately non-electrical CMVB529 placeholder footprint.

This is NOT a pinout.  It exists so the v2 board can reserve the correct
12 x 12 mm, 0.5 mm-pitch, 529-ball land area while AMD package data, the exact
OPN and the Vivado part are still unavailable.  It must stay out of the
schematic/netlist and must not be routed or fabricated.

Sources for the mechanical assumptions:
  * UG575 v1.23 Table 4-1: CMVA529 is listed as 12 x 12 mm for XCSU10P/25P/35P
  * UG575 v1.23 Table 8-1: at 0.50 mm pitch the PCB land is 0.28 mm opening,
    0.30 mm maximum diameter
  * DS930 / SPEC.md §1.15.3: XCSU65P in CMVB529, 12 x 12 mm, 0.5 mm pitch,
    529 balls.  The public AMD package archive checked 2026-11-30 contains no
    xcsu65p*cmvb529* per-pin file, so this is a placeholder only.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from kicad_common import ROW_LETTERS, esc, property_block, write_if_changed

BODY_MM = 12.0
PITCH_MM = 0.50
GRID = 23
PAD_MM = 0.30
ROWS = ROW_LETTERS[:GRID]


def footprint() -> str:
    half = BODY_MM / 2
    crt = half + 0.25
    lines: list[str] = []
    a = lines.append
    a('(footprint "XCSU65P_CMVB529_PROVISIONAL"')
    a("\t(version 20260206)")
    a('\t(generator "pcie_hw_accelerator/gen_cmvb529_placeholder.py")')
    a('\t(generator_version "10.0")')
    a('\t(layer "F.Cu")')
    a(
        '\t(descr "PROVISIONAL PLACEHOLDER ONLY - XCSU65P CMVB529, 12x12 mm, 0.5 mm pitch, 23x23 grid. '
        'Not a pinout: no AMD per-pin package data was available. Do not route, net, fabricate or program.")'
    )
    a('\t(tags "PLACEHOLDER PROVISIONAL CMVB529 XCSU65P")')
    a(property_block("Reference", "U", 0, -crt - 1.3, "F.SilkS", hide=False))
    a(property_block("Value", "XCSU65P_CMVB529_PROVISIONAL", 0, crt + 1.3, "F.Fab", hide=False))
    a(property_block("Footprint", "pcie_local:XCSU65P_CMVB529_PROVISIONAL", 0, 0, "F.Fab", hide=True))
    a(property_block("Datasheet", "https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/spartan-ultrascale-plus.html", 0, 0, "F.Fab"))
    a(property_block("Description", "PROVISIONAL CMVB529 land-area placeholder; not a pinout", 0, 0, "F.Fab"))
    a("\t(attr smd exclude_from_bom exclude_from_pos_files)")
    a("\t(duplicate_pad_numbers_are_jumpers no)")

    for layer, h, width in (("F.Fab", half, 0.1), ("F.SilkS", half - 0.11, 0.12), ("F.CrtYd", crt, 0.05)):
        a("\t(fp_rect")
        a(f"\t\t(start {-h:g} {-h:g})")
        a(f"\t\t(end {h:g} {h:g})")
        a(f"\t\t(stroke (width {width:g}) (type solid))")
        a(f'\t\t(layer "{layer}")')
        a("\t)")
    # Pin-1/A1 marker.
    a("\t(fp_poly")
    a("\t\t(pts")
    for x, y in ((-half - 0.9, -half), (-half, -half), (-half, -half - 0.9)):
        a(f"\t\t\t(xy {x:g} {y:g})")
    a("\t\t)")
    a("\t\t(stroke (width 0.1) (type solid))")
    a("\t\t(fill yes)")
    a('\t\t(layer "F.SilkS")')
    a("\t)")
    # Big warning on the comment layer.
    a('\t(fp_text user "PROVISIONAL PLACEHOLDER - NOT A PINOUT - DO NOT ROUTE"')
    a("\t\t(at 0 0 0)")
    a('\t\t(layer "Cmts.User")')
    a("\t\t(effects (font (size 0.8 0.8) (thickness 0.1)))")
    a("\t)")

    x_mid = (GRID - 1) / 2
    for r in range(GRID):
        for c in range(GRID):
            ball = f"{ROWS[r]}{c + 1}"
            x = (c - x_mid) * PITCH_MM
            y = (r - x_mid) * PITCH_MM
            a(f'\t(pad "{esc(ball)}" smd circle')
            a(f"\t\t(at {x:g} {y:g})")
            a(f"\t\t(size {PAD_MM:g} {PAD_MM:g})")
            a("\t\t(property pad_prop_bga)")
            a('\t\t(layers "F.Cu" "F.Mask" "F.Paste")')
            a("\t)")
    a(")")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--libdir", type=Path, default=Path(__file__).resolve().parents[1] / "lib")
    args = ap.parse_args()
    write_if_changed(
        args.libdir / "pcie_local.pretty" / "XCSU65P_CMVB529_PROVISIONAL.kicad_mod",
        footprint(),
    )


if __name__ == "__main__":
    main()
