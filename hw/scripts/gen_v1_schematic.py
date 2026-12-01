#!/usr/bin/env python3
"""Generate the v1 connectivity schematic.

Everything on the sheet is produced from data, not from hand placement:

* U1  XCAU7P-SBVC484   -- all 13 symbol units, every ball either wired to a
                          net, tied to a power rail, or explicitly no-connect.
* U2/U3 S80KS5122      -- both HyperRAMs, all 7 units each.
* J1  M2_M_KEY         -- the M.2 Key-M card-edge connector (67 contacts).
* #FLG PWR_FLAG        -- one per power rail so ERC sees a driver.

Ball -> net assignments come from ``constraints/au7p_pcie.xdc`` (user I/O),
the fixed GTH quad map, and the device pin names (power/ground).  Signal nets
are joined by local labels on a single flat sheet.

This is a *connectivity* schematic, not a fabrication drawing: regulators,
decoupling and the HyperRAM reference resistor are not captured yet, and the
whole design remains PROVISIONAL.

Run: python3 hw/scripts/gen_v1_schematic.py [--stock-power DIR]
"""
from __future__ import annotations

import argparse
import math
import re
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_common import (
    emit_sexpr,
    esc,
    parse_sexpr,
    sexpr_all,
    sexpr_get,
    uid,
    write_if_changed,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LIB = ROOT / "lib" / "pcie_local.kicad_symdir"
XDC = ROOT / "vivado" / "constraints" / "au7p_pcie.xdc"
OUT = ROOT / "project" / "v1_au7p" / "pcie_snn_v1.kicad_sch"

AMD_DATASHEET = (
    "https://www.amd.com/en/products/adaptive-socs-and-fpgas/fpga/"
    "artix-ultrascale-plus.html"
)

WIRE = 5.08
GRID = 1.27
SHEET_UUID = str(uuid.uuid5(uuid.NAMESPACE_DNS, "pcie_hw_accelerator/v1_schematic"))
PROJECT = "pcie_snn_v1"

# GTH quad 124: fixed device pins, not part of the user-I/O XDC.
# PET = host transmit -> card receive (FPGA RX).  PER = host receive ->
# card transmit (FPGA TX), per the PCI-SIG M.2 direction convention.
GTH_NETS = {
    "AA21": "PCIE_RX0_P", "AA22": "PCIE_RX0_N",
    "AB19": "PCIE_TX0_P", "AB20": "PCIE_TX0_N",
    "W21": "PCIE_RX1_P", "W22": "PCIE_RX1_N",
    "Y19": "PCIE_TX1_P", "Y20": "PCIE_TX1_N",
    "U21": "PCIE_RX2_P", "U22": "PCIE_RX2_N",
    "V19": "PCIE_TX2_P", "V20": "PCIE_TX2_N",
    "R21": "PCIE_RX3_P", "R22": "PCIE_RX3_N",
    "T19": "PCIE_TX3_P", "T20": "PCIE_TX3_N",
    "AA17": "PCIE_REFCLK_P", "AA18": "PCIE_REFCLK_N",
}

# M.2 Key-M, card-side nets.  Pins 59-66 are the key notch and do not exist.
M2_NETS = {
    "1": "GND", "2": "VCC_3V3", "3": "GND", "4": "VCC_3V3",
    "5": "PCIE_TX3_N", "7": "PCIE_TX3_P", "9": "GND",
    "11": "PCIE_RX3_N", "12": "VCC_3V3", "13": "PCIE_RX3_P",
    "14": "VCC_3V3", "15": "GND", "16": "VCC_3V3",
    "17": "PCIE_TX2_N", "18": "VCC_3V3", "19": "PCIE_TX2_P",
    "21": "GND", "23": "PCIE_RX2_N", "25": "PCIE_RX2_P",
    "27": "GND", "29": "PCIE_TX1_N", "31": "PCIE_TX1_P",
    "33": "GND", "35": "PCIE_RX1_N", "37": "PCIE_RX1_P",
    "39": "GND", "41": "PCIE_TX0_N", "43": "PCIE_TX0_P",
    "45": "GND", "47": "PCIE_RX0_N", "49": "PCIE_RX0_P",
    "50": "PERST_N", "51": "GND",
    "52": "GND",  # CLKREQ# held low: the card always wants REFCLK
    "53": "PCIE_REFCLK_N", "55": "PCIE_REFCLK_P",
    "57": "GND", "70": "VCC_3V3", "71": "GND", "72": "VCC_3V3",
    "73": "GND", "74": "VCC_3V3", "75": "GND",
}

POWER_NETS = [
    "GND",
    "VCCINT",
    "VCCAUX",
    "MGTAVCC",
    "MGTAVTT",
    "MGTVCCAUX",
    "VCC_1V8",
    "VCC_3V3",
]


# --------------------------------------------------------------------------
# Symbol library parsing
# --------------------------------------------------------------------------


@dataclass
class Pin:
    number: str
    name: str
    x: float
    y: float
    angle: int
    length: float
    etype: str


@dataclass
class Sym:
    lib_id: str
    name: str
    node: list
    units: dict[int, dict]


def pins_of(node: list) -> list[Pin]:
    out: list[Pin] = []
    for p in sexpr_all(node, "pin"):
        at = sexpr_get(p, "at")
        length = sexpr_get(p, "length")
        name = sexpr_get(p, "name")
        number = sexpr_get(p, "number")
        if not (at and length and name and number):
            continue
        out.append(
            Pin(
                number=number[1].strip('"'),
                name=name[1].strip('"'),
                x=float(at[1]),
                y=float(at[2]),
                angle=int(float(at[3])),
                length=float(length[1]),
                etype=p[1],
            )
        )
    return out


def rects_of(node: list) -> list[tuple[float, float, float, float]]:
    out = []
    for r in sexpr_all(node, "rectangle"):
        s, e = sexpr_get(r, "start"), sexpr_get(r, "end")
        out.append((float(s[1]), float(s[2]), float(e[1]), float(e[2])))
    return out


def parse_units(top: list, base_name: str) -> dict[int, dict]:
    blocks = []
    prefix = base_name + "_"
    for child in sexpr_all(top, "symbol"):
        nm = child[1].strip('"')
        if not nm.startswith(prefix):
            continue
        u_s, _, c_s = nm[len(prefix):].partition("_")
        if u_s.isdigit() and c_s.isdigit():
            blocks.append((int(u_s), child))
    real = sorted({u for u, _ in blocks if u != 0}) or [1]
    units = {u: {"pins": [], "rects": []} for u in real}
    for u, node in blocks:
        for target in (real if u == 0 else [u]):
            units[target]["pins"].extend(pins_of(node))
            units[target]["rects"].extend(rects_of(node))
    return units


def load_symbol(path: Path, name: str, lib_id: str) -> Sym:
    lib = parse_sexpr(path.read_text())[0]
    top = None
    for s in sexpr_all(lib, "symbol"):
        if s[1].strip('"') == name:
            top = s
            break
    if top is None:
        raise SystemExit(f"{name} not found in {path}")
    units = parse_units(top, name)
    top[1] = f'"{lib_id}"'
    return Sym(lib_id=lib_id, name=name, node=top, units=units)


# --------------------------------------------------------------------------
# Net assignment
# --------------------------------------------------------------------------


def parse_xdc(path: Path) -> dict[str, str]:
    nets: dict[str, str] = {}
    pattern = re.compile(
        r"set_property\s+PACKAGE_PIN\s+(\S+)\s+\[get_ports\s+\{?([^\}\]]+)\}?\]"
    )
    for m in pattern.finditer(path.read_text()):
        ball, port = m.group(1), m.group(2)
        net = port.upper().replace("[", "").replace("]", "")
        nets[ball] = net
    return nets


def fpga_net(pin: Pin, xdc: dict[str, str]) -> str | None:
    if pin.number in xdc:
        net = xdc[pin.number]
        # F20/status_led is constrained but has no LED on the v1 board.
        return None if net == "STATUS_LED" else net
    if pin.number in GTH_NETS:
        return GTH_NETS[pin.number]
    n = pin.name
    if n in ("GND", "GNDADC", "RSVDGND"):
        return "GND"
    if n.startswith("VCCINT") or n == "VCCBRAM":
        return "VCCINT"
    if n.startswith("VCCAUX") or n in ("VCCADC", "VBATT"):
        return "VCCAUX"
    if n.startswith("MGTAVCC"):
        return "MGTAVCC"
    if n.startswith("MGTAVTT"):
        return "MGTAVTT"
    if n.startswith("MGTVCCAUX"):
        return "MGTVCCAUX"
    if n.startswith("MGTAVTTRCAL"):
        # Needs an external precision resistor to GND; not captured yet.
        return None
    if n == "STATUS_LED":
        return None
    if n.startswith("VCCO_"):
        bank = n.split("_")[1]
        # HyperRAM and the PCIe-control banks are 1.8 V; the rest are 3.3 V.
        return "VCC_1V8" if bank in ("65", "66", "84", "85") else "VCC_3V3"
    return None


def hyperram_net(prefix: str, pin: Pin) -> str | None:
    n = pin.name
    if n.startswith("DQ"):
        return f"{prefix}_{n}"
    if n == "CK":
        return f"{prefix}_CK"
    if n in ("CK_n", "CK_N"):
        return f"{prefix}_CK_N"
    if n in ("CS_n", "CS_N"):
        return f"{prefix}_CS_N"
    if n == "RWDS":
        return f"{prefix}_RWDS"
    if n in ("RESET_n", "RESET_N"):
        return f"{prefix}_RESET_N"
    if n in ("VCC", "VCCQ"):
        return "VCC_1V8"
    if n in ("VSS", "VSSQ"):
        return "GND"
    return None  # RFU: reserved, leave unconnected


# --------------------------------------------------------------------------
# S-expression node builders
# --------------------------------------------------------------------------


def fmt(v: float) -> str:
    v = round(v, 4)
    if v == 0:
        v = 0.0
    return f"{v:g}"


def snap(v: float) -> float:
    return round(v / GRID) * GRID


def wire_node(x1, y1, x2, y2) -> list:
    return [
        "wire",
        ["pts", ["xy", fmt(x1), fmt(y1)], ["xy", fmt(x2), fmt(y2)]],
        ["stroke", ["width", "0"], ["type", "default"]],
        ["uuid", f'"{uid()}"'],
    ]


def label_node(net, x, y, angle, justify) -> list:
    return [
        "label",
        f'"{esc(net)}"',
        ["at", fmt(x), fmt(y), str(angle)],
        ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", justify, "bottom"]],
        ["uuid", f'"{uid()}"'],
    ]


def no_connect_node(x, y) -> list:
    return ["no_connect", ["at", fmt(x), fmt(y)], ["uuid", f'"{uid()}"']]


def text_node(text, x, y, size=1.27, bold=False) -> list:
    font = ["font", ["size", fmt(size), fmt(size)]]
    if bold:
        font.append(["bold", "yes"])
    return [
        "text",
        f'"{esc(text)}"',
        ["at", fmt(x), fmt(y), "0"],
        ["effects", font, ["justify", "left", "bottom"]],
        ["uuid", f'"{uid()}"'],
    ]


def property_node(name, value, x, y, show=False, justify="left") -> list:
    eff = ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", justify]]
    if not show:
        eff.append(["hide", "yes"])
    return [
        "property",
        f'"{name}"',
        f'"{esc(value)}"',
        ["at", fmt(x), fmt(y), "0"],
        eff,
    ]


def symbol_description(sym: Sym) -> str:
    for p in sexpr_all(sym.node, "property"):
        if p[1].strip('"') == "Description":
            return p[2].strip('"')
    return ""


def instance_node(sym: Sym, ref, value, footprint, x, y, unit,
                  ref_at, val_at, show_value, in_bom=True,
                  datasheet="~") -> list:
    node = [
        "symbol",
        ["lib_id", f'"{sym.lib_id}"'],
        ["at", fmt(x), fmt(y), "0"],
        ["unit", str(unit)],
        ["exclude_from_sim", "no"],
        ["in_bom", "yes" if in_bom else "no"],
        ["on_board", "yes"],
        ["dnp", "no"],
        ["uuid", f'"{uid()}"'],
        property_node("Reference", ref, ref_at[0], ref_at[1], show=True),
        property_node("Value", value, val_at[0], val_at[1], show=show_value),
        property_node("Footprint", footprint, x, y, show=False),
        property_node("Datasheet", datasheet, x, y, show=False),
        property_node("Description", symbol_description(sym), x, y, show=False),
    ]
    for p in sym.units[unit]["pins"]:
        node.append(["pin", f'"{p.number}"', ["uuid", f'"{uid()}"']])
    node.append(
        [
            "instances",
            [
                "project",
                f'"{PROJECT}"',
                [
                    "path",
                    f'"/{SHEET_UUID}"',
                    ["reference", f'"{ref}"'],
                    ["unit", str(unit)],
                ],
            ],
        ]
    )
    return node


def outward(pin: Pin) -> tuple[int, int]:
    """Unit vector from the pin's connection point away from the body.

    Symbol Y is up, schematic Y is down, hence the sign flip on Y.
    """
    angle = (pin.angle + 180) % 360
    dx = round(math.cos(math.radians(angle)))
    dy = round(math.sin(math.radians(angle)))
    return dx, -dy


# --------------------------------------------------------------------------
# Placement
# --------------------------------------------------------------------------


def unit_extent(sym: Sym, unit: int):
    pins = sym.units[unit]["pins"]
    rects = sym.units[unit]["rects"]
    xs = [p.x for p in pins] + [v for r in rects for v in (r[0], r[2])]
    ys = [p.y for p in pins] + [v for r in rects for v in (r[1], r[3])]
    return min(xs), min(ys), max(xs), max(ys)


def place_unit(out, sym, unit, ref, value, footprint, cx, cy, net_fn,
               show_value=False, unit_note=None, in_bom=True,
               datasheet="~"):
    minx, miny, maxx, maxy = unit_extent(sym, unit)
    bx = snap(cx - (minx + maxx) / 2)
    by = snap(cy + (miny + maxy) / 2)

    ref_at = (bx + minx, by - miny + 4)
    val_at = (bx + minx, by - miny + 6.5)
    out.append(
        instance_node(sym, ref, value, footprint, bx, by, unit,
                      ref_at, val_at, show_value, in_bom=in_bom,
                      datasheet=datasheet)
    )

    for p in sym.units[unit]["pins"]:
        px, py = bx + p.x, by - p.y
        net = net_fn(p)
        if net:
            dx, dy = outward(p)
            ex, ey = px + dx * WIRE, py + dy * WIRE
            out.append(wire_node(px, py, ex, ey))
            angle = 180 if dx < 0 else 0
            out.append(label_node(net, ex, ey, angle, "right" if angle else "left"))
        else:
            out.append(no_connect_node(px, py))

    if unit_note:
        out.append(text_node(unit_note, bx, by - maxy - 3.0, 1.5, bold=True))


def place_pwr_flag(out, sym, ref, net, x, y):
    out.append(
        instance_node(
            sym, ref, "PWR_FLAG", "", x, y, 1,
            (x - 1.0, y - 1.0), (x, y + 4.0), show_value=False,
        )
    )
    out.append(wire_node(x, y, x, y + WIRE))
    out.append(label_node(net, x, y + WIRE, 0, "left"))


# --------------------------------------------------------------------------
# Build
# --------------------------------------------------------------------------


def build(stock_power: Path) -> str:
    fpga = load_symbol(LIB / "XCAU7P_SBVC484.kicad_sym", "XCAU7P_SBVC484",
                       "pcie_local:XCAU7P_SBVC484")
    hyper = load_symbol(LIB / "HyperRAM_S80KS5122.kicad_sym", "HyperRAM_S80KS5122",
                        "pcie_local:HyperRAM_S80KS5122")
    m2 = load_symbol(LIB / "M2_M_KEY.kicad_sym", "M2_M_KEY", "pcie_local:M2_M_KEY")
    flag = load_symbol(stock_power / "PWR_FLAG.kicad_sym", "PWR_FLAG", "power:PWR_FLAG")

    xdc = parse_xdc(XDC)
    if not xdc:
        raise SystemExit(f"no PACKAGE_PIN assignments parsed from {XDC}")

    body: list = []

    # --- U1: FPGA, 13 units in a 4x4 grid on the left of the sheet --------
    fpga_cells = [
        (110, 90), (270, 90), (430, 90), (590, 90),
        (110, 240), (270, 240), (430, 240), (590, 240),
        (110, 390), (270, 390), (430, 390), (590, 390),
        (270, 540),
    ]
    unit_notes = {
        1: "Config", 2: "Bank 65", 3: "Bank 66", 4: "Bank 84",
        5: "Bank 85", 6: "Bank 86", 7: "Bank 104", 8: "Bank 105",
        9: "Bank 106", 10: "GTH 124 (PCIe x4)", 11: "Power",
        12: "Ground 1", 13: "Ground 2",
    }
    for unit in sorted(fpga.units):
        cx, cy = fpga_cells[unit - 1]
        place_unit(
            body, fpga, unit, "U1", "XCAU7P-SBVC484-2-I",
            "pcie_local:XCAU7P_SBVC484", cx, cy,
            lambda p: fpga_net(p, xdc),
            show_value=False, unit_note=unit_notes.get(unit),
            datasheet=AMD_DATASHEET,
        )

    # --- U2/U3: HyperRAM, all 7 units each -------------------------------
    for part, prefix, cx in (("U2", "HR0", 760), ("U3", "HR1", 930)):
        for i, unit in enumerate(sorted(hyper.units)):
            cy = 60 + i * 105
            place_unit(
                body, hyper, unit, part, "S80KS5122GABHI020",
                "pcie_local:HyperRAM_S80KS5122_BGA-24", cx, cy,
                lambda p, pref=prefix: hyperram_net(pref, p),
                show_value=(unit == sorted(hyper.units)[0]),
            )

    # --- J1: M.2 Key-M ---------------------------------------------------
    place_unit(
        body, m2, 1, "J1", "M2_M_KEY",
        "Connector_PCBEdge:M.2_2280-xx-M", 1080, 260,
        lambda p: M2_NETS.get(p.number),
        show_value=True,
        # The M.2 card edge is the PCB itself, not a purchased part; the stock
        # footprint is flagged exclude_from_bom/exclude_from_pos_files and the
        # symbol instance has to agree or schematic-parity DRC complains.
        in_bom=False,
    )

    # --- Power flags ------------------------------------------------------
    for i, net in enumerate(POWER_NETS):
        place_pwr_flag(
            body, flag, f"#FLG{i + 1:02d}", net,
            snap(63.5 + i * 63.5), snap(760),
        )

    # --- Notes ------------------------------------------------------------
    notes = [
        "PROVISIONAL - NOT FOR FABRICATION",
        "Generated by hw/scripts/gen_v1_schematic.py. Edit the generator, not this sheet.",
        "Connectivity only: regulators, decoupling and the HyperRAM reference resistor are not captured.",
        "HyperRAM S80KS5122 is a 1.8 V part: VCCO_84/85 and VCC/VCCQ are VCC_1V8.",
        "au7p_pcie.xdc still says LVCMOS33 for hr0/hr1 and must be changed to LVCMOS18.",
        "M.2 Key-M: pads 59-66 are the key notch (no contacts). REFCLK is on 53/55, PERST# on 50.",
        "PCIe direction: FPGA MGTHTXP/N -> M.2 PERn/p (card TX); MGTHRXP/N <- M.2 PETn/p (card RX).",
        "CLKREQ# (pin 52) is tied to GND so the host keeps REFCLK running.",
        "F20/status_led is a spare. MGTAVTTRCAL/MGTRREF need precision resistors; MGTREFCLK1 is unused.",
    ]
    for i, note in enumerate(notes):
        body.append(text_node(note, 30, 788 + i * 3.4, 1.0, bold=(i == 0)))

    title = [
        "title_block",
        ["title", '"PCIe SNN accelerator v1 - AU7P + 2x HyperRAM"'],
        ["date", '"2026-12-01"'],
        ["rev", '"0.2"'],
        ["comment", "1", '"PROVISIONAL - NOT FOR FABRICATION"'],
        ["comment", "2", '"Generated connectivity schematic; see hw/scripts/gen_v1_schematic.py"'],
    ]

    root = [
        "kicad_sch",
        ["version", "20260306"],
        ["generator", '"gen_v1_schematic.py"'],
        ["generator_version", '"10.0"'],
        ["uuid", f'"{SHEET_UUID}"'],
        ["paper", '"A0"'],
        title,
        ["lib_symbols", fpga.node, hyper.node, m2.node, flag.node],
        *body,
        ["sheet_instances", ["path", '"/"', ["page", '"1"']]],
    ]
    return emit_sexpr(root) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--stock-power",
        type=Path,
        default=Path("/tmp/opencode/kicad-app/squashfs-root/usr/share/kicad/symbols/power.kicad_symdir"),
    )
    args = ap.parse_args()
    write_if_changed(OUT, build(args.stock_power))


if __name__ == "__main__":
    main()
