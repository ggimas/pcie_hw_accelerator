#!/usr/bin/env python3
"""Generate a minimal routing-test board for FreeRouting.

Places the AU7P FPGA and one HyperRAM on a small board, connects 11 nets
between them, and exports a KiCad board file.  The goal is to get preliminary
routing insight (escape routing feasibility) before the real board is routed.

Run:
  python3 hw/scripts/gen_routing_test.py
Then in KiCad: File -> Export -> Specctra DSN, run FreeRouting, import SES.
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from kicad_common import board_footprint, emit_sexpr, uid, write_if_changed

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "lib"
OUT = HERE.parent / "project" / "routing_test"

KICAD_FP = Path("/tmp/opencode/kicad-app/squashfs-root/usr/share/kicad/footprints")

# Nets: name -> (fpga_ball, hyperram_pad)
NETS = {
    "HR_DQ0": ("C1", "C1"),
    "HR_DQ1": ("C2", "C2"),
    "HR_DQ2": ("C3", "C3"),
    "HR_DQ3": ("C4", "C4"),
    "HR_DQ4": ("D1", "D1"),
    "HR_DQ5": ("D2", "D2"),
    "HR_DQ6": ("D3", "D3"),
    "HR_DQ7": ("D4", "D4"),
    "HR_CK":  ("E1", "A2"),
    "HR_CS":  ("E2", "A3"),
    "HR_RWDS":("E3", "A4"),
}

def add_net_to_pad(fp, pad_name, net_name):
    """Add (net "name") to a specific pad in a footprint instance."""
    for pad in fp:
        if not (isinstance(pad, list) and pad and pad[0] == "pad"):
            continue
        if len(pad) < 2 or pad[1].strip('"') != pad_name:
            continue
        # insert net before the closing of the pad
        # find if net already exists
        has_net = any(isinstance(c, list) and c and c[0] == "net" for c in pad)
        if not has_net:
            pad.insert(len(pad) - 1, ["net", f'"{net_name}"'])
        return True
    return False

# Same page-offset rule as gen_boards.py: the sheet origin is the top-left
# corner, so a local frame centred on (0, 0) would plot off-sheet.
ORIGIN_X = 60.0
ORIGIN_Y = 60.0


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    # Create FPGA footprint (no value needed)
    fpga = board_footprint(
        LIB / "pcie_local.pretty" / "XCAU7P_SBVC484.kicad_mod",
        lib_name="pcie_local",
        reference="U1",
        value="XCAU7P-SBVC484",
        at=(ORIGIN_X, ORIGIN_Y, 0),
    )

    # Create HyperRAM footprint
    hyperram = board_footprint(
        KICAD_FP / "Package_BGA.pretty/BGA-24_6x8mm_Layout5x5_P1.0mm.kicad_mod",
        lib_name="Package_BGA",
        reference="U2",
        value="HyperRAM",
        at=(ORIGIN_X, ORIGIN_Y - 30, 0),
    )

    # Assign nets to pads
    for net_name, (fpga_ball, hr_pad) in NETS.items():
        ok1 = add_net_to_pad(fpga, fpga_ball, net_name)
        ok2 = add_net_to_pad(hyperram, hr_pad, net_name)
        if not (ok1 and ok2):
            print(f"WARNING: could not assign {net_name} (fpga={ok1}, hr={ok2})")

    # Build board
    lines = [
        "(kicad_pcb",
        "\t(version 20260206)",
        '\t(generator "gen_routing_test.py")',
        '\t(generator_version "10.0")',
        "\t(general (thickness 1.6) (legacy_teardrops no))",
        '\t(paper "A4")',
        "\t(title_block (title \"Routing test - FPGA + HyperRAM\"))",
        "\t(layers",
        '\t\t(0 "F.Cu" signal)',
        '\t\t(2 "B.Cu" signal)',
        '\t\t(5 "F.SilkS" user "F.Silkscreen")',
        '\t\t(7 "B.SilkS" user "B.Silkscreen")',
        '\t\t(1 "F.Mask" user)',
        '\t\t(3 "B.Mask" user)',
        '\t\t(13 "F.Paste" user)',
        '\t\t(15 "B.Paste" user)',
        '\t\t(17 "Dwgs.User" user "User.Drawings")',
        '\t\t(19 "Cmts.User" user "User.Comments")',
        '\t\t(21 "Eco1.User" user "User.Eco1")',
        '\t\t(23 "Eco2.User" user "User.Eco2")',
        '\t\t(25 "Edge.Cuts" user)',
        '\t\t(27 "Margin" user)',
        '\t\t(31 "F.CrtYd" user "F.Courtyard")',
        '\t\t(29 "B.CrtYd" user "B.Courtyard")',
        '\t\t(35 "F.Fab" user "F.Fabrication")',
        '\t\t(33 "B.Fab" user "B.Fabrication")',
        "\t)",
        '\t(net 0 "")',
    ]
    for i, (name, _) in enumerate(NETS.items(), start=1):
        lines.append(f'\t(net {i} "{name}")')

    lines.append(emit_sexpr(fpga, 1))
    lines.append(emit_sexpr(hyperram, 1))

    # Board outline (simple rectangle)
    lines.append(
        f'\t(gr_rect (start {ORIGIN_X - 15:g} {ORIGIN_Y - 15:g})'
        f' (end {ORIGIN_X + 15:g} {ORIGIN_Y + 15:g})'
        ' (stroke (width 0.1) (type solid)) (fill none) (layer "Edge.Cuts")'
        f' (uuid "{uid()}"))'
    )

    lines.append("\t(embedded_fonts no)")
    lines.append(")")

    out = OUT / "routing_test.kicad_pcb"
    write_if_changed(out, "\n".join(lines) + "\n")
    print(f"Created {out}")
    print(f"Nets: {len(NETS)}")

if __name__ == "__main__":
    main()
