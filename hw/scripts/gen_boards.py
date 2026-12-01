#!/usr/bin/env python3
"""Generate the provisional KiCad floorplan boards.

Two independent projects are produced, because the variants use different
FPGAs, different memories and different power trees:

  hw/project/v1_au7p/pcie_snn_v1.kicad_pcb   AU7P SBVC484 + 2x HyperRAM site
  hw/project/v2_su65p/pcie_snn_v2.kicad_pcb  SU65P CMVB529 placeholder + 1
                                             populated x16 LPDDR4 + 1 DNP site

Neither board is routed, has a netlist, or is fit for fabrication.  They exist
to fix the mechanical envelope (the M.2 2280 outline comes from the stock
Connector_PCBEdge footprint), to place the BGA sites, to reserve the power and
configuration areas, and to make the second-channel DNP decision visible in
the ECAD data itself (SPEC.md 1.15.3.1).

Run with --check to validate the generated boards with kicad-cli.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from kicad_common import (
    board_footprint,
    emit_sexpr,
    sexpr_get,
    uid,
    write_if_changed,
)

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "lib"
PROJECT = HERE.parent / "project"

KICAD_FOOTPRINTS = Path(
    "/tmp/opencode/kicad-app/squashfs-root/usr/share/kicad/footprints"
)
M2_EDGE = "Connector_PCBEdge.pretty/M.2_2280-xx-M.kicad_mod"
BGA24 = "Package_BGA.pretty/BGA-24_6x8mm_Layout5x5_P1.0mm.kicad_mod"
FBGA96 = "Package_BGA.pretty/FBGA-96_9x13mm_Layout9x16_P0.8mm.kicad_mod"

DATE = "2026-11-30"

# Boards are laid out in a local frame whose origin is the M.2 connector, which
# puts most of the card at negative coordinates.  KiCad's sheet origin is the
# top-left corner of the page, so negative coordinates plot off-sheet and
# PDF/SVG/Gerber output comes out blank.  Everything is therefore shifted by
# this offset before it is written; local coordinates above stay readable.
ORIGIN_X = 100.0
ORIGIN_Y = 100.0


def _shift_into_page(node: list) -> None:
    """Move a footprint's own (at ...) onto the page.

    Only the footprint-level ``at`` is touched: the pads' ``at`` values are
    local to the footprint and must stay put.
    """
    at = sexpr_get(node, "at")
    if at is not None:
        at[1] = f"{float(at[1]) + ORIGIN_X:g}"
        at[2] = f"{float(at[2]) + ORIGIN_Y:g}"

# Six-layer 1.60 mm planning stackup.  Layers: F / In1 / In2 / In3 / In4 / B.
# Thicknesses sum to exactly 1.60 mm; impedance targets still have to be
# solved with the real fab's prepreg after the part and rate are frozen.
LAYERS = """\
	(layers
		(0 "F.Cu" signal)
		(4 "In1.Cu" signal)
		(6 "In2.Cu" signal)
		(8 "In3.Cu" signal)
		(10 "In4.Cu" signal)
		(2 "B.Cu" signal)
		(9 "F.Adhes" user "F.Adhesive")
		(11 "B.Adhes" user "B.Adhesive")
		(13 "F.Paste" user)
		(15 "B.Paste" user)
		(5 "F.SilkS" user "F.Silkscreen")
		(7 "B.SilkS" user "B.Silkscreen")
		(1 "F.Mask" user)
		(3 "B.Mask" user)
		(17 "Dwgs.User" user "User.Drawings")
		(19 "Cmts.User" user "User.Comments")
		(21 "Eco1.User" user "User.Eco1")
		(23 "Eco2.User" user "User.Eco2")
		(25 "Edge.Cuts" user)
		(27 "Margin" user)
		(31 "F.CrtYd" user "F.Courtyard")
		(29 "B.CrtYd" user "B.Courtyard")
		(35 "F.Fab" user)
		(33 "B.Fab" user)
	)"""


def _stackup() -> str:
    def copper(name: str, thickness: str) -> str:
        return (
            f'\t\t\t(layer "{name}"\n'
            '\t\t\t\t(type "copper")\n'
            f"\t\t\t\t(thickness {thickness})\n"
            "\t\t\t)"
        )

    def dielectric(n: int, kind: str, thickness: str, material: str, er: str) -> str:
        return (
            f'\t\t\t(layer "dielectric {n}"\n'
            f'\t\t\t\t(type "{kind}")\n'
            '\t\t\t\t(color "FR4 natural")\n'
            f"\t\t\t\t(thickness {thickness})\n"
            f'\t\t\t\t(material "{material}")\n'
            f"\t\t\t\t(epsilon_r {er})\n"
            "\t\t\t\t(loss_tangent 0.02)\n"
            "\t\t\t)"
        )

    entries = [
        '\t\t\t(layer "F.SilkS"\n\t\t\t\t(type "Top Silk Screen")\n\t\t\t\t(color "White")\n\t\t\t)',
        '\t\t\t(layer "F.Paste"\n\t\t\t\t(type "Top Solder Paste")\n\t\t\t)',
        '\t\t\t(layer "F.Mask"\n\t\t\t\t(type "Top Solder Mask")\n\t\t\t\t(color "Green")\n\t\t\t\t(thickness 0.01)\n\t\t\t)',
        copper("F.Cu", "0.035"),
        dielectric(1, "prepreg", "0.10", "2116 RC58%", "4.45"),
        copper("In1.Cu", "0.0175"),
        dielectric(2, "core", "0.58", "FR4", "4.6"),
        copper("In2.Cu", "0.0175"),
        dielectric(3, "prepreg", "0.10", "2116 RC58%", "4.45"),
        copper("In3.Cu", "0.0175"),
        dielectric(4, "core", "0.58", "FR4", "4.6"),
        copper("In4.Cu", "0.0175"),
        dielectric(5, "prepreg", "0.10", "2116 RC58%", "4.45"),
        copper("B.Cu", "0.035"),
        '\t\t\t(layer "B.Mask"\n\t\t\t\t(type "Bottom Solder Mask")\n\t\t\t\t(color "Green")\n\t\t\t\t(thickness 0.01)\n\t\t\t)',
        '\t\t\t(layer "B.Paste"\n\t\t\t\t(type "Bottom Solder Paste")\n\t\t\t)',
        '\t\t\t(layer "B.SilkS"\n\t\t\t\t(type "Bottom Silk Screen")\n\t\t\t\t(color "White")\n\t\t\t)',
        '\t\t\t(copper_finish "ENIG")',
        "\t\t\t(dielectric_constraints yes)",
    ]
    return "\t\t(stackup\n" + "\n".join(entries) + "\n\t\t)"


SETUP = """\
	(setup
{stackup}
		(pad_to_mask_clearance 0)
		(allow_soldermask_bridges_in_footprints no)
		(tenting
			(front yes)
			(back yes)
		)
		(covering
			(front no)
			(back no)
		)
		(plugging
			(front no)
			(back no)
		)
		(capping no)
		(filling no)
		(pcbplotparams
			(layerselection 0x00000000_00000000_55555755_5755f5ff)
			(plot_on_all_layers_selection 0x00000000_00000000_00000000_00000000)
			(disableapertmacros no)
			(usegerberextensions no)
			(usegerberattributes no)
			(usegerberadvancedattributes yes)
			(creategerberjobfile yes)
			(dashed_line_dash_ratio 12)
			(dashed_line_gap_ratio 3)
			(svgprecision 6)
			(plotframeref no)
			(mode 1)
			(useauxorigin no)
			(pdf_front_fp_property_popups yes)
			(pdf_back_fp_property_popups yes)
			(pdf_metadata yes)
			(pdf_single_document no)
			(dxfpolygonmode yes)
			(dxfimperialunits yes)
			(dxfusepcbnewfont yes)
			(psnegative no)
			(psa4output no)
			(plot_black_and_white yes)
			(sketchpadsonfab no)
			(plotpadnumbers no)
			(hidednponfab no)
			(sketchdnponfab yes)
			(crossoutdnponfab yes)
			(subtractmaskfromsilk no)
			(outputformat 1)
			(mirror no)
			(drillshape 0)
			(scaleselection 1)
			(outputdirectory "fab/")
		)
	)"""


def gr_rect(x0: float, y0: float, x1: float, y1: float, layer: str, width: float = 0.15) -> list:
    return [
        "gr_rect",
        ["start", f"{x0:g}", f"{y0:g}"],
        ["end", f"{x1:g}", f"{y1:g}"],
        ["stroke", ["width", f"{width:g}"], ["type", "dash"]],
        ["fill", "none"],
        ["layer", f'"{layer}"'],
        ["uuid", f'"{uid()}"'],
    ]


def gr_text(text: str, x: float, y: float, layer: str, size: float = 1.0, bold: bool = False) -> list:
    font = [["size", f"{size:g}", f"{size:g}"], ["thickness", f"{size * 0.15:g}"]]
    if bold:
        font.append(["bold", "yes"])
    return [
        "gr_text",
        f'"{text}"',
        ["at", f"{x:g}", f"{y:g}", "0"],
        ["layer", f'"{layer}"'],
        ["uuid", f'"{uid()}"'],
        ["effects", ["font"] + font, ["justify", "left", "top"]],
    ]


def note_block(lines: list[str], x: float, y: float, step: float = 1.6, size: float = 1.2) -> str:
    """Note block placed outside the card outline, on User.Comments.

    The heading is 1.8x the body size, so the body starts below it rather than
    one ``step`` later -- otherwise the two overlap.
    """
    out = [emit_sexpr(gr_text(lines[0], x, y, "Cmts.User", size * 1.8, bold=True))]
    body_y = y + size * 1.8 * 1.4
    for i, line in enumerate(lines[1:]):
        out.append(emit_sexpr(gr_text(line, x, body_y + i * step, "Cmts.User", size)))
    return "\n".join(out)


def build_board(
    *,
    title: str,
    comments: list[str],
    footprints: list[list],
    zones: list[tuple[str, float, float, float, float]],
    notes: list[str],
) -> str:
    parts = [
        "(kicad_pcb",
        "\t(version 20260206)",
        '\t(generator "pcie_hw_accelerator/gen_boards.py")',
        '\t(generator_version "10.0")',
        "\t(general",
        "\t\t(thickness 1.6)",
        "\t\t(legacy_teardrops no)",
        "\t)",
        '\t(paper "A3")',
        "\t(title_block",
        f'\t\t(title "{title}")',
        f'\t\t(date "{DATE}")',
        '\t\t(rev "0.1")',
        *[f'\t\t(comment {i} "{c}")' for i, c in enumerate(comments, start=1)],
        "\t)",
        LAYERS,
        SETUP.format(stackup=_stackup()),
        '\t(net 0 "")',
    ]

    for fp in footprints:
        _shift_into_page(fp)
        parts.append(emit_sexpr(fp, 1))

    dx, dy = ORIGIN_X, ORIGIN_Y
    for label, x0, y0, x1, y1 in zones:
        parts.append(emit_sexpr(gr_rect(x0 + dx, y0 + dy, x1 + dx, y1 + dy, "Dwgs.User"), 1))
        parts.append(emit_sexpr(gr_text(label, x0 + 0.4 + dx, y0 + 0.4 + dy, "Dwgs.User", 1.2, bold=True), 1))

    # Notes go below the card: the zone labels inside the outline overflow to
    # the right, so the empty area under the board is the safe place.
    parts.append(note_block(notes, 20.0, ORIGIN_Y + 20.0))
    parts.append("\t(embedded_fonts no)")
    parts.append(")")
    return "\n".join(parts) + "\n"


def v1_au7p() -> str:
    footprints = [
        board_footprint(
            KICAD_FOOTPRINTS / M2_EDGE,
            lib_name="Connector_PCBEdge",
            reference="J1",
            value="M.2_2280-M",
            at=(0, 0, 0),
        ),
        board_footprint(
            LIB / "pcie_local.pretty" / "XCAU7P_SBVC484.kicad_mod",
            lib_name="pcie_local",
            reference="U1",
            value="XCAU7P-SBVC484",
            at=(0, -24, 0),
        ),
        board_footprint(
            LIB / "pcie_local.pretty" / "HyperRAM_S80KS5122_BGA-24.kicad_mod",
            lib_name="pcie_local",
            reference="U2",
            value="S80KS5122GABHI020",
            at=(-6, -44, 0),
        ),
        board_footprint(
            LIB / "pcie_local.pretty" / "HyperRAM_S80KS5122_BGA-24.kicad_mod",
            lib_name="pcie_local",
            reference="U3",
            value="S80KS5122GABHI020",
            at=(6, -44, 0),
        ),
    ]
    zones = [
        ("PWR: 3V3 -> VCCINT/VCCAUX/VCCBRAM + VCCO banks (parts TBD)", -10.5, -62.5, 10.5, -54.0),
        ("QSPI config flash + JTAG/TAP (pins pending Vivado I/O planning)", -10.5, -71.0, 10.5, -64.0),
    ]
    notes = [
        "PROVISIONAL - NOT FOR FABRICATION",
        "v1 floorplan: XCAU7P-SBVC484 + 2x HyperRAM, M.2 2280 M-key, 6-layer 1.6 mm",
        "Mechanical envelope only: no netlist, no routing, no copper pours. See SPEC.md 1.19.",
        "U1 footprint/symbol generated from AMD public pinout (usaall.zip, 2025-07-22) and UG575 v1.23;",
        "   19x19 mm body, 22x22 ball grid at 0.8 mm pitch, A1 at (-8.4,-8.4), 0.40 mm max lands.",
        "   The AMD pinout data is project-local and gitignored; do not redistribute it.",
        "U2/U3 HyperRAM 24-ball 6x8 mm sites use the project-local",
        "   HyperRAM_S80KS5122 symbol/footprint (generated from the Infineon",
        "   datasheet Rev. C).  Part selected: S80KS5122GABHI020 (industrial,",
        "   -40 to +85 C).  DigiKey has an EDA/CAD Models link for this part.",
        "v1.5 DDR4 variant (one 96-ball x16 DDR4 in place of U2/U3) is documented in",
        "   hw/project/BUILD_MATRIX.md and is not generated until the DDR4 part is chosen (SPEC.md 1.16).",
        "Stackup: 6 layers, 1.60 mm nominal, ENIG. Impedance targets (PCIe Gen3 x4 ~85 ohm diff) still",
        "   to be solved with the real fab; this is a planning stackup, not a fab release.",
    ]
    return build_board(
        title="PCIe SNN accelerator v1 - AU7P SBVC484 + 2x HyperRAM",
        comments=[
            "PROVISIONAL - NOT FOR FABRICATION",
            "Floorplan skeleton generated by hw/scripts/gen_boards.py",
            "See SPEC.md 1.19 and hw/project/BUILD_MATRIX.md",
        ],
        footprints=footprints,
        zones=zones,
        notes=notes,
    )


def v2_su65p() -> str:
    footprints = [
        board_footprint(
            KICAD_FOOTPRINTS / M2_EDGE,
            lib_name="Connector_PCBEdge",
            reference="J1",
            value="M.2_2280-M",
            at=(0, 0, 0),
        ),
        board_footprint(
            LIB / "pcie_local.pretty" / "XCSU65P_CMVB529_PROVISIONAL.kicad_mod",
            lib_name="pcie_local",
            reference="U1",
            value="XCSU65P-CMVB529-PROVISIONAL",
            at=(0, -18, 0),
            reset_attrs=True,
            exclude_from_bom=True,
        ),
        board_footprint(
            LIB / "pcie_local.pretty" / "LPDDR4_x16_BGA-200_10x14.5mm_MO-311.kicad_mod",
            lib_name="pcie_local",
            reference="U2",
            value="LPDDR4_x16_256Mb",
            at=(0, -36, 0),
        ),
        board_footprint(
            LIB / "pcie_local.pretty" / "LPDDR4_x16_BGA-200_10x14.5mm_MO-311.kicad_mod",
            lib_name="pcie_local",
            reference="U3",
            value="LPDDR4_x16_256Mb_DNP",
            at=(0, -54, 0),
            dnp=True,
            exclude_from_bom=True,
        ),
    ]
    zones = [
        (
            "PWR + LPDDR4 PMIC (size for TWO devices) + QSPI + JTAG",
            -10.5,
            -71.0,
            10.5,
            -60.5,
        ),
    ]
    notes = [
        "PROVISIONAL - NOT FOR FABRICATION",
        "v2 floorplan: XCSU65P-CMVB529 placeholder + 1x x16 LPDDR4 populated + 1x DNP, 6-layer 1.6 mm",
        "U1 is a FOOTPRINT-ONLY MECHANICAL PLACEHOLDER (12x12 mm, 0.5 mm pitch, 23x23 grid).",
        "   AMD publishes no per-pin CMVB529 file; Vivado 2026.2 has XCSU65P only in SBVA1024.",
        "   Do not route it and do not assign nets until AMD supplies the exact pinout (SPEC.md 1.18/1.19).",
        "U2 x16 LPDDR4, 200-ball MO-311 10x14.5 mm: POPULATED on the first build. Ball map from the",
        "   ISSI IS43/46LQ16256A/AL datasheet Rev. A2 (x16 table), verified pad-for-pad against the",
        "   stock KiCad BGA-200 land pattern. The exact ordered DRAM part is still open.",
        "U3 is the reserved second-channel footprint: DNP, no BOM line, no position-file entry",
        "   (SPEC.md 1.15.3.1). It still has to be included in SI and length-match planning, and the",
        "   LPDDR4 PMIC must be sized and both channel rails routed for two devices now.",
        "Stackup: 6 layers 1.60 mm nominal is the planning minimum; UG583 prefers <131 mil for LPDDR4",
        "   rate, so expect 8 layers in production. 0.5 mm BGA escape is the main routing risk.",
        "Nothing on this board is routed or electrically verified.",
    ]
    return build_board(
        title="PCIe SNN accelerator v2 - SU65P CMVB529 + x16 LPDDR4 (second channel DNP)",
        comments=[
            "PROVISIONAL - NOT FOR FABRICATION",
            "U1 CMVB529 is a mechanical placeholder - do not route",
            "U3 second LPDDR4 channel is DNP / excluded from BOM (SPEC 1.15.3.1)",
        ],
        footprints=footprints,
        zones=zones,
        notes=notes,
    )



def v1_5_ddr4() -> str:
    footprints = [
        board_footprint(
            KICAD_FOOTPRINTS / M2_EDGE,
            lib_name="Connector_PCBEdge",
            reference="J1",
            value="M.2_2280-M",
            at=(0, 0, 0),
        ),
        board_footprint(
            LIB / "pcie_local.pretty" / "XCAU7P_SBVC484.kicad_mod",
            lib_name="pcie_local",
            reference="U1",
            value="XCAU7P-SBVC484",
            at=(0, -24, 0),
        ),
        board_footprint(
            KICAD_FOOTPRINTS / FBGA96,
            lib_name="Package_BGA",
            reference="U2",
            value="IS43QR16256B-083RBL",
            at=(0, -44, 0),
        ),
    ]
    zones = [
        ("PWR: 3V3 -> VCCINT/VCCAUX + 1.2V VDD/VDDQ + 2.5V VPP (parts TBD)", -10.5, -62.5, 10.5, -54.0),
        ("QSPI config flash + JTAG/TAP (pins pending Vivado I/O planning)", -10.5, -71.0, 10.5, -64.0),
    ]
    notes = [
        "PROVISIONAL - NOT FOR FABRICATION",
        "v1.5 floorplan: XCAU7P-SBVC484 + 1x x16 DDR4, M.2 2280 M-key, 6-layer 1.6 mm",
        "Interim fallback variant: same FPGA as v1, memory site swapped for one 96-ball",
        "   x16 DDR4 (9x13 mm, 0.8 mm pitch).  See SPEC.md 1.16 for bandwidth/BOM.",
        "Mechanical envelope only: no netlist, no routing, no copper pours.",
        "U1 footprint/symbol generated from AMD public pinout (usaall.zip, 2025-07-22).",
        "U2 uses the stock KiCad FBGA-96 land pattern as a placeholder: part selected",
        "   as ISSI IS43QR16256B-083RBL (4 Gb x16, commercial, ~$51 one-off).",
        "   Verify ballout against the ISSI datasheet and DS931 rate limit before",
        "   population.  DigiKey has an EDA/CAD Models link for the industrial",
        "DDR4 needs VPP = 2.5 V, VDD/VDDQ = 1.2 V, SSTL12 on HP I/O banks via MIG.",
        "Stackup: 6 layers, 1.60 mm nominal, ENIG.  PCIe Gen3 x4 ~85 ohm diff target.",
    ]
    return build_board(
        title="PCIe SNN accelerator v1.5 - AU7P SBVC484 + x16 DDR4 (interim fallback)",
        comments=[
            "PROVISIONAL - NOT FOR FABRICATION",
            "Floorplan skeleton generated by hw/scripts/gen_boards.py",
            "See SPEC.md 1.16 and hw/project/BUILD_MATRIX.md",
        ],
        footprints=footprints,
        zones=zones,
        notes=notes,
    )



BOARDS = {
    "v1_au7p": ("pcie_snn_v1.kicad_pcb", v1_au7p),
    "v2_su65p": ("pcie_snn_v2.kicad_pcb", v2_su65p),
    "v1_5_ddr4": ("pcie_snn_v1_5.kicad_pcb", v1_5_ddr4),
}


def validate(board: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / "svg"
        svg.mkdir()
        subprocess.run(
            [
                "kicad-cli",
                "pcb",
                "export",
                "svg",
                "--mode-multi",
                "-o",
                str(svg),
                "-l",
                "F.Cu,In1.Cu,B.Cu,Edge.Cuts,Dwgs.User,Cmts.User",
                str(board),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        produced = sorted(p.name for p in svg.iterdir())
        if not any(name.endswith("Edge_Cuts.svg") for name in produced):
            raise SystemExit(f"{board}: no Edge.Cuts plot produced")
        print(f"  {board.name}: {len(produced)} layers plotted")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="validate with kicad-cli")
    args = ap.parse_args()

    for project, (filename, builder) in BOARDS.items():
        out = PROJECT / project / filename
        write_if_changed(out, builder())
        if args.check:
            validate(out)

    if args.check and shutil.which("kicad-cli") is None:
        raise SystemExit("kicad-cli not found")


if __name__ == "__main__":
    main()
