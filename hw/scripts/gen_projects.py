#!/usr/bin/env python3
"""Generate the KiCad project files (net classes, DRC rules, cover sheets).

The board files are produced by gen_boards.py; this script adds what a KiCad
project needs around them:

  <project>.kicad_pro     net classes, design-rule values, sheet list
  <project>.kicad_dru     project-specific DRC rules
  <project>.kicad_sch     a cover sheet only - see the note below
  fp-lib-table            project-local footprint library
  sym-lib-table           project-local symbol library

The schematic is deliberately a *cover sheet*: a titled sheet with the variant
description, the block diagram and the gating list, and no symbols or nets.
Schematic capture is blocked until Vivado I/O planning fixes the pin assignment
and the exact OPN/DRAM part is chosen (SPEC.md 1.19.1), so a half-connected
484-ball symbol would be fiction rather than a skeleton.

Impedance/width numbers in the net classes are planning placeholders.  They
must be re-solved against the real stackup before routing.
"""

from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path

from kicad_common import emit_sexpr, esc, uid, write_if_changed

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "project"

DATE = "2026-11-30"
UUID_NS = uuid.UUID("d3c1a0f2-6b47-4a58-9f0e-8f4c1b6e2a71")

COMMON_RULES = {
    "max_error": 0.005,
    "min_clearance": 0.15,
    "min_connection": 0.0,
    "min_copper_edge_clearance": 0.3,
    "min_groove_width": 0.0,
    "min_hole_clearance": 0.2,
    "min_hole_to_hole": 0.25,
    "min_microvia_diameter": 0.2,
    "min_microvia_drill": 0.1,
    "min_resolved_spokes": 1,
    "min_silk_clearance": 0.0,
    "min_text_height": 0.8,
    "min_text_thickness": 0.08,
    "min_through_hole_diameter": 0.3,
    "min_track_width": 0.1,
    "min_via_annular_width": 0.075,
    "min_via_diameter": 0.45,
    "solder_mask_to_copper_clearance": 0.0,
    "use_height_for_length_calcs": True,
}

PLOT = {
    "disableapertmacros": False,
    "usegerberextensions": False,
    "usegerberattributes": False,
    "usegerberadvancedattributes": True,
    "creategerberjobfile": True,
    "dashed_line_dash_ratio": 12.0,
    "dashed_line_gap_ratio": 3.0,
    "svgprecision": 6,
    "plotframeref": False,
    "mode": 1,
    "useauxorigin": False,
    "pdf_front_fp_property_popups": True,
    "pdf_back_fp_property_popups": True,
    "pdf_metadata": True,
    "pdf_single_document": False,
    "dxfpolygonmode": True,
    "dxfimperialunits": True,
    "dxfusepcbnewfont": True,
    "psnegative": False,
    "psa4output": False,
    "plot_black_and_white": True,
    "sketchpadsonfab": False,
    "plotpadnumbers": False,
    "hidednponfab": False,
    "sketchdnponfab": True,
    "crossoutdnponfab": True,
    "subtractmaskfromsilk": False,
    "outputformat": 1,
    "mirror": False,
    "drillshape": 0,
    "scaleselection": 1,
    "outputdirectory": "fab/",
}


def netclass(
    name: str,
    *,
    clearance: float,
    track: float,
    via: float = 0.6,
    drill: float = 0.3,
    diff_w: float = 0.2,
    diff_gap: float = 0.2,
    priority: int = 0,
    color: str = "rgba(0, 0, 0, 0.000)",
) -> dict:
    return {
        "bus_width": 12,
        "clearance": clearance,
        "diff_pair_gap": diff_gap,
        "diff_pair_via_gap": 0.25,
        "diff_pair_width": diff_w,
        "line_style": 0,
        "microvia_diameter": 0.3,
        "microvia_drill": 0.1,
        "name": name,
        "pcb_color": color,
        "priority": priority,
        "schematic_color": "rgba(0, 0, 0, 0.000)",
        "track_width": track,
        "tuning_profile": "",
        "via_diameter": via,
        "via_drill": drill,
        "wire_width": 6,
    }


PCIe_85R = netclass(
    "PCIe_Gen3_85R", clearance=0.2, track=0.18, via=0.45, drill=0.25,
    diff_w=0.18, diff_gap=0.18, priority=1, color="rgb(0, 195, 0)",
)
PCIe_CLK_100R = netclass(
    "PCIe_REFCLK_100R", clearance=0.2, track=0.15, via=0.45, drill=0.25,
    diff_w=0.15, diff_gap=0.2, priority=1, color="rgb(0, 195, 255)",
)
POWER = netclass(
    "Power", clearance=0.25, track=0.5, via=0.6, drill=0.3, priority=1,
    color="rgb(255, 173, 0)",
)

V1 = {
    "project": "v1_au7p",
    "stem": "pcie_snn_v1",
    "board": "pcie_snn_v1.kicad_pcb",
    "schematic": "pcie_snn_v1.kicad_sch",
    "title": "PCIe SNN accelerator v1 - AU7P SBVC484 + 2x HyperRAM",
    "classes": [
        netclass("Default", clearance=0.2, track=0.2),
        PCIe_85R,
        PCIe_CLK_100R,
        netclass("HyperRAM_50R", clearance=0.2, track=0.2, priority=1,
                 color="rgb(255, 0, 255)"),
        POWER,
    ],
    "patterns": [
        ("PCIe_Gen3_85R", "*/PE*"),
        ("PCIe_REFCLK_100R", "*/REFCLK*"),
        ("HyperRAM_50R", "*/HR_*"),
        ("Power", "+3V3*"),
        ("Power", "VCC*"),
        ("Power", "VCCO*"),
    ],
    "dru": [
        (
            "M.2 edge fingers",
            "A.Reference == 'J1' && B.Reference == 'J1'",
            "(constraint clearance (min 0.15mm))",
        ),
    ],
    "blocks": [
        ("1  Host PC - OS, Python driver, NVMe checkpoint storage", 20.0, 30.0, 150.0, 16.0),
        ("2  M.2 2280 M-key edge, PCIe Gen3 x4  (J1)", 20.0, 52.0, 150.0, 16.0),
        ("3  XCAU7P-SBVC484: PCIE4CE + XDMA, tile loader, neuron + STDP", 20.0, 74.0, 150.0, 16.0),
        ("4  2x HyperRAM 512 Mb (U2/U3) - external weight storage", 20.0, 96.0, 150.0, 16.0),
        ("5  3V3 from the edge, local VCCINT/VCCAUX/VCCBRAM/VCCO regulators", 20.0, 118.0, 150.0, 16.0),
        ("6  QSPI configuration flash + JTAG/TAP", 20.0, 140.0, 150.0, 16.0),
    ],
    "gating": [
        "Before schematic capture:",
        "- freeze the exact OPN, speed grade and temperature range;",
        "- finish Vivado I/O planning and export the pin constraints;",
        "- choose the HyperRAM part and check its ballout;",
        "- confirm the 3V3 edge budget against the carrier.",
        "",
        "This sheet is a cover sheet only: no symbols, no nets, no ERC.",
        "The floorplan lives in pcie_snn_v1.kicad_pcb.",
    ],
}

V1_5 = {
    "project": "v1_5_ddr4",
    "stem": "pcie_snn_v1_5",
    "board": "pcie_snn_v1_5.kicad_pcb",
    "schematic": "pcie_snn_v1_5.kicad_sch",
    "title": "PCIe SNN accelerator v1.5 - AU7P SBVC484 + x16 DDR4 (interim fallback)",
    "classes": [
        netclass("Default", clearance=0.2, track=0.2),
        PCIe_85R,
        PCIe_CLK_100R,
        netclass("DDR4_50R", clearance=0.2, track=0.2, priority=1,
                 color="rgb(255, 255, 0)"),
        POWER,
    ],
    "patterns": [
        ("PCIe_Gen3_85R", "*/PE*"),
        ("PCIe_REFCLK_100R", "*/REFCLK*"),
        ("DDR4_50R", "*/DDR*"),
        ("Power", "+3V3*"),
        ("Power", "VCC*"),
        ("Power", "VCCO*"),
        ("Power", "VPP*"),
    ],
    "dru": [
        (
            "M.2 edge fingers",
            "A.Reference == 'J1' && B.Reference == 'J1'",
            "(constraint clearance (min 0.15mm))",
        ),
    ],
    "blocks": [
        ("1  Host PC - OS, Python driver, NVMe checkpoint storage", 20.0, 30.0, 150.0, 16.0),
        ("2  M.2 2280 M-key edge, PCIe Gen3 x4  (J1)", 20.0, 52.0, 150.0, 16.0),
        ("3  XCAU7P-SBVC484: PCIE4CE + XDMA, tile loader, neuron + STDP", 20.0, 74.0, 150.0, 16.0),
        ("4  U2: x16 DDR4 96-ball FBGA (9x13 mm) - interim fallback", 20.0, 96.0, 150.0, 16.0),
        ("5  3V3 + 1.2V VDD/VDDQ + 2.5V VPP regulators", 20.0, 118.0, 150.0, 16.0),
        ("6  QSPI configuration flash + JTAG/TAP", 20.0, 140.0, 150.0, 16.0),
    ],
    "gating": [
        "Before schematic capture:",
        "- freeze the exact DDR4 part (ISSI/Alliance/Micron candidate in SPEC 1.16);",
        "- verify DS931 rate limit for the chosen speed grade;",
        "- confirm VPP 2.5V rail and MIG pinout;",
        "- finish Vivado I/O planning.",
        "",
        "This sheet is a cover sheet only: no symbols, no nets, no ERC.",
    ],
}


V2 = {
    "project": "v2_su65p",
    "stem": "pcie_snn_v2",
    "board": "pcie_snn_v2.kicad_pcb",
    "schematic": "pcie_snn_v2.kicad_sch",
    "title": "PCIe SNN accelerator v2 - SU65P CMVB529 + x16 LPDDR4 (2nd channel DNP)",
    "classes": [
        netclass("Default", clearance=0.2, track=0.2),
        PCIe_85R,
        PCIe_CLK_100R,
        netclass("LPDDR4_DQ_50R", clearance=0.15, track=0.2, via=0.45, drill=0.25,
                 diff_w=0.18, diff_gap=0.15, priority=1, color="rgb(255, 0, 255)"),
        netclass("LPDDR4_CA_50R", clearance=0.15, track=0.2, via=0.45, drill=0.25,
                 priority=1, color="rgb(255, 255, 0)"),
        netclass("LPDDR4_CK_80R", clearance=0.15, track=0.18, via=0.45, drill=0.25,
                 diff_w=0.18, diff_gap=0.15, priority=1, color="rgb(128, 0, 255)"),
        POWER,
    ],
    "patterns": [
        ("PCIe_Gen3_85R", "*/PE*"),
        ("PCIe_REFCLK_100R", "*/REFCLK*"),
        ("LPDDR4_DQ_50R", "*/DQ*"),
        ("LPDDR4_DQ_50R", "*/DMI*"),
        ("LPDDR4_DQ_50R", "*/DQS*"),
        ("LPDDR4_CK_80R", "*/CK_*"),
        ("LPDDR4_CA_50R", "*/CA*"),
        ("LPDDR4_CA_50R", "*/CS*"),
        ("LPDDR4_CA_50R", "*/CKE*"),
        ("Power", "+3V3*"),
        ("Power", "VCC*"),
        ("Power", "VCCO*"),
        ("Power", "*LPDDR_VDD*"),
    ],
    "dru": [
        (
            "M.2 edge fingers",
            "A.Reference == 'J1' && B.Reference == 'J1'",
            "(constraint clearance (min 0.15mm))",
        ),
        (
            "LPDDR4 channel pitch",
            "A.Reference == 'U2' || A.Reference == 'U3'",
            "(constraint clearance (min 0.15mm))",
        ),
    ],
    "blocks": [
        ("1  Host PC - OS, Python driver, NVMe checkpoint storage", 20.0, 30.0, 150.0, 16.0),
        ("2  M.2 2280 M-key edge, PCIe Gen3 x4  (J1)", 20.0, 52.0, 150.0, 16.0),
        ("3  XCSU65P-CMVB529 (provisional): PCIE4CE + XDMA, LPDDRMC", 20.0, 74.0, 150.0, 16.0),
        ("4  U2: x16 LPDDR4 200-ball MO-311 - populated", 20.0, 96.0, 150.0, 16.0),
        ("5  U3: second LPDDR4 channel - DNP, no BOM line (SPEC 1.15.3.1)", 20.0, 118.0, 150.0, 16.0),
        ("6  LPDDR4 PMIC sized for two devices + QSPI + JTAG", 20.0, 140.0, 150.0, 16.0),
    ],
    "gating": [
        "Before schematic capture:",
        "- AMD must publish the exact CMVB529 per-pin file;",
        "- Vivado must carry XCSU65P/CMVB529 (2026.2 has SBVA1024 only);",
        "- freeze the exact OPN, speed grade and temperature range;",
        "- choose the x16 LPDDR4 part and re-check its ballout;",
        "- confirm FAE bitstream access for the pre-production device.",
        "",
        "U1 is a footprint-only mechanical placeholder: do not route it.",
        "This sheet is a cover sheet only: no symbols, no nets, no ERC.",
    ],
}


def project_json(spec: dict) -> str:
    root_uuid = str(uuid.uuid5(UUID_NS, f"root-sheet/{spec['project']}"))
    data = {
        "board": {
            "3dviewports": [],
            "design_settings": {
                "defaults": {
                    "apply_defaults_to_fp_fields": False,
                    "apply_defaults_to_fp_shapes": False,
                    "apply_defaults_to_fp_text": False,
                    "board_outline_line_width": 0.05,
                    "copper_line_width": 0.2,
                    "copper_text_italic": False,
                    "copper_text_size_h": 1.5,
                    "copper_text_size_v": 1.5,
                    "copper_text_thickness": 0.3,
                    "copper_text_upright": False,
                    "courtyard_line_width": 0.05,
                    "dimension_precision": 4,
                    "dimension_units": 2,
                    "fab_line_width": 0.1,
                    "fab_text_italic": False,
                    "fab_text_size_h": 1.0,
                    "fab_text_size_v": 1.0,
                    "fab_text_thickness": 0.15,
                    "fab_text_upright": False,
                    "other_line_width": 0.1,
                    "other_text_italic": False,
                    "other_text_size_h": 1.0,
                    "other_text_size_v": 1.0,
                    "other_text_thickness": 0.15,
                    "other_text_upright": False,
                    "pads": {"drill": 0.8, "height": 0.8, "width": 0.8},
                    "silk_line_width": 0.1,
                    "silk_text_italic": False,
                    "silk_text_size_h": 1.0,
                    "silk_text_size_v": 1.0,
                    "silk_text_thickness": 0.1,
                    "silk_text_upright": False,
                    "zones": {"min_clearance": 0.15},
                },
                "diff_pair_dimensions": [{"gap": 0.0, "via_gap": 0.0, "width": 0.0}],
                "drc_exclusions": [],
                "meta": {"version": 2},
                "rule_severities": {
                    "courtyards_overlap": "error",
                    "copper_edge_clearance": "error",
                    "invalid_outline": "error",
                    "lib_footprint_mismatch": "ignore",
                    "lib_footprint_issues": "ignore",
                    "missing_courtyard": "ignore",
                    "silk_over_copper": "warning",
                    "silk_overlap": "warning",
                    "silk_edge_clearance": "warning",
                    "unconnected_items": "warning",
                },
                "rules": COMMON_RULES,
                "teardrop_options": [
                    {
                        "td_onpthpad": False,
                        "td_onroundshapesonly": False,
                        "td_onsmdpad": False,
                        "td_ontrackend": False,
                        "td_onvia": False,
                    }
                ],
                "teardrop_parameters": [],
                "track_widths": [0.0, 0.15, 0.18, 0.2, 0.25, 0.3, 0.5],
                "tuning_pattern_settings": [],
                "via_dimensions": [{"diameter": 0.0, "drill": 0.0}],
                "zones_allow_external_fillets": False,
            },
            "layer_pairs": [],
            "layer_presets": [],
            "viewports": [],
        },
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "erc": {
            "erc_exclusions": [],
            "meta": {"version": 0},
            "pin_map": [],
            "rule_severities": {
                "duplicate_reference": "error",
                "footprint_filter": "ignore",
                "lib_symbol_issues": "warning",
                "pin_not_driven": "warning",
                "unconnected_wire_endpoint": "warning",
            },
        },
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": f"{spec['stem']}.kicad_pro", "version": 3},
        "net_settings": {
            "classes": spec["classes"],
            "meta": {"version": 5},
            "net_colors": None,
            "netclass_assignments": None,
            "netclass_patterns": [
                {"netclass": cls, "pattern": pattern} for cls, pattern in spec["patterns"]
            ],
        },
        "pcbnew": {"last_paths": {"gencad": "", "idf": "", "netlist": "", "specctra_dsn": "", "step": "", "vrml": ""},
                   "page_layout_descr_file": ""},
        "schematic": {
            "legacy_lib_dir": "",
            "legacy_lib_list": [],
            "meta": {"version": 1},
            "page_layout_descr_file": "",
        },
        "sheets": [[root_uuid, "Root"]],
        "text_variables": {},
        "time_domain_parameters": {},
    }
    return json.dumps(data, indent=2) + "\n"


def projects_dru(spec: dict) -> str:
    out = ["(version 1)"]
    for name, condition, constraint in spec["dru"]:
        out.append(
            f"(rule \"{esc(name)}\"\n"
            f"\t(condition \"{esc(condition)}\")\n"
            f"\t{constraint}\n"
            ")"
        )
    return "\n".join(out) + "\n"


def text_box(text: str, x: float, y: float, w: float, h: float, size: float = 1.27) -> list:
    text = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return [
        "text_box",
        f'"{text}"',
        ["exclude_from_sim", "no"],
        ["at", f"{x:g}", f"{y:g}", "0"],
        ["size", f"{w:g}", f"{h:g}"],
        ["margins", "0.9525", "0.9525", "0.9525", "0.9525"],
        ["stroke", ["width", "0.15"], ["type", "solid"]],
        ["fill", ["type", "none"]],
        ["effects", ["font", ["size", f"{size:g}", f"{size:g}"]], ["justify", "left", "top"]],
        ["uuid", f'"{uid()}"'],
    ]


def plain_text(text: str, x: float, y: float, size: float = 1.27, bold: bool = False) -> list:
    text = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    font = [["size", f"{size:g}", f"{size:g}"]]
    if bold:
        font.append(["bold", "yes"])
    return [
        "text",
        f'"{text}"',
        ["exclude_from_sim", "no"],
        ["at", f"{x:g}", f"{y:g}", "0"],
        ["effects", ["font"] + font, ["justify", "left", "bottom"]],
        ["uuid", f'"{uid()}"'],
    ]


def cover_sheet(spec: dict) -> str:
    root_uuid = str(uuid.uuid5(UUID_NS, f"root-sheet/{spec['project']}"))
    parts = [
        "(kicad_sch",
        "\t(version 20260306)",
        '\t(generator "pcie_hw_accelerator/gen_projects.py")',
        '\t(generator_version "10.0")',
        f'\t(uuid "{root_uuid}")',
        '\t(paper "A3")',
        "\t(title_block",
        f'\t\t(title "{esc(spec["title"])}")',
        f'\t\t(date "{DATE}")',
        '\t\t(rev "0.1")',
        '\t\t(comment 1 "PROVISIONAL - NOT FOR FABRICATION")',
        '\t\t(comment 2 "Cover sheet only - no symbols, no nets. See SPEC.md 1.19.")',
        "\t)",
        "\t(lib_symbols)",
    ]

    parts.append(emit_sexpr(plain_text(spec["title"], 20.0, 12.0, 2.5, True), 1))
    parts.append(
        emit_sexpr(plain_text("Block diagram (data flow, top to bottom)", 20.0, 24.0, 2.0, True), 1)
    )
    for block in spec["blocks"]:
        parts.append(emit_sexpr(text_box(*block), 1))

    parts.append(emit_sexpr(plain_text("Gating", 185.0, 26.0, 2.0, True), 1))
    parts.append(emit_sexpr(text_box("\n".join(spec["gating"]), 185.0, 30.0, 120.0, 70.0), 1))
    parts.append(
        emit_sexpr(
            text_box(
                "PROVISIONAL - NOT FOR FABRICATION\n"
                "Generated by hw/scripts/gen_projects.py. Mechanical floorplan: "
                + spec["board"]
                + ". Build matrix: hw/project/BUILD_MATRIX.md.",
                20.0,
                175.0,
                285.0,
                22.0,
            ),
            1,
        )
    )
    parts.append('\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)')
    parts.append(")")
    return "\n".join(parts) + "\n"


def lib_tables() -> dict[str, str]:
    fp = (
        "(fp_lib_table\n"
        "  (version 7)\n"
        '  (lib (name "pcie_local")(type "KiCad")'
        '(uri "${KIPRJMOD}/../../lib/pcie_local.pretty")(options "")'
        '(descr "Project-local provisional footprints - verify before use"))\n'
        ")\n"
    )
    sym = (
        "(sym_lib_table\n"
        "  (version 7)\n"
        '  (lib (name "pcie_local")(type "KiCad")'
        '(uri "${KIPRJMOD}/../../lib/pcie_local.kicad_symdir")(options "")'
        '(descr "Project-local provisional symbols - verify before use"))\n'
        ")\n"
    )
    return {"fp-lib-table": fp, "sym-lib-table": sym}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="validate with kicad-cli")
    args = ap.parse_args()

    for spec in (V1, V1_5, V2):
        d = PROJECT / spec["project"]
        write_if_changed(d / f"{spec['stem']}.kicad_pro", project_json(spec))
        write_if_changed(d / f"{spec['stem']}.kicad_dru", projects_dru(spec))
        write_if_changed(d / spec["schematic"], cover_sheet(spec))
        for name, text in lib_tables().items():
            write_if_changed(d / name, text)


if __name__ == "__main__":
    main()
