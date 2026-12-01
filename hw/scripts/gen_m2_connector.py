#!/usr/bin/env python3
"""Generate the project-local M.2 Key-M card-edge connector symbol.

The v1 board is the *module*: it plugs into a host M.2 Key-M socket, so the
schematic connector is drawn from the card's point of view.  Pin numbers and
the key notch (positions 59-66 have no contacts) follow the PCI-SIG M.2
(Next Generation Form Factor) specification and match the stock
``Connector_PCBEdge:M.2_2280-xx-M`` footprint used on the board.

Signal direction is the card's direction:
  * ``PERn/p`` are driven by the card (host receive pair)  -> output
  * ``PETn/p`` are received by the card (host transmit pair) -> input
  * ``REFCLKn/p``, ``PERST#``, ``DEVSLP``, ``SUSCLK``       -> input
  * ``CLKREQ#``, ``PEWAKE#``, ``ALERT#``, ``LED_1#``        -> output

The earlier hand-written table in ``docs/IO_PLANNING.md`` put PCIe lanes on
pins 59-66, which do not exist on a Key-M card edge.  This generator uses the
verified pinout and the document has been corrected to match.

Run: python3 hw/scripts/gen_m2_connector.py
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kicad_common import esc, symbol_property_block, write_if_changed

HERE = Path(__file__).resolve().parent
LIBDIR = HERE.parent / "lib" / "pcie_local.kicad_symdir"
OUT = LIBDIR / "M2_M_KEY.kicad_sym"

# pin number -> (name, electrical type)
PINS: dict[int, tuple[str, str]] = {
    1: ("GND", "power_in"),
    2: ("3V3", "power_in"),
    3: ("GND", "power_in"),
    4: ("3V3", "power_in"),
    5: ("PERn3", "output"),
    6: ("NC", "no_connect"),
    7: ("PERp3", "output"),
    8: ("NC", "no_connect"),
    9: ("GND", "power_in"),
    10: ("LED_1#", "output"),
    11: ("PETn3", "input"),
    12: ("3V3", "power_in"),
    13: ("PETp3", "input"),
    14: ("3V3", "power_in"),
    15: ("GND", "power_in"),
    16: ("3V3", "power_in"),
    17: ("PERn2", "output"),
    18: ("3V3", "power_in"),
    19: ("PERp2", "output"),
    20: ("NC", "no_connect"),
    21: ("GND", "power_in"),
    22: ("NC", "no_connect"),
    23: ("PETn2", "input"),
    24: ("NC", "no_connect"),
    25: ("PETp2", "input"),
    26: ("NC", "no_connect"),
    27: ("GND", "power_in"),
    28: ("NC", "no_connect"),
    29: ("PERn1", "output"),
    30: ("NC", "no_connect"),
    31: ("PERp1", "output"),
    32: ("NC", "no_connect"),
    33: ("GND", "power_in"),
    34: ("NC", "no_connect"),
    35: ("PETn1", "input"),
    36: ("NC", "no_connect"),
    37: ("PETp1", "input"),
    38: ("DEVSLP", "input"),
    39: ("GND", "power_in"),
    40: ("SMB_CLK", "bidirectional"),
    41: ("PERn0", "output"),
    42: ("SMB_DATA", "bidirectional"),
    43: ("PERp0", "output"),
    44: ("ALERT#", "output"),
    45: ("GND", "power_in"),
    46: ("NC", "no_connect"),
    47: ("PETn0", "input"),
    48: ("NC", "no_connect"),
    49: ("PETp0", "input"),
    50: ("PERST#", "input"),
    51: ("GND", "power_in"),
    52: ("CLKREQ#", "passive"),  # tied low on the card
    53: ("REFCLKn", "input"),
    54: ("PEWAKE#", "output"),
    55: ("REFCLKp", "input"),
    56: ("NC", "no_connect"),
    57: ("GND", "power_in"),
    58: ("NC", "no_connect"),
    67: ("NC", "no_connect"),
    68: ("SUSCLK", "input"),
    69: ("PEDET", "input"),
    70: ("3V3", "power_in"),
    71: ("GND", "power_in"),
    72: ("3V3", "power_in"),
    73: ("GND", "power_in"),
    74: ("3V3", "power_in"),
    75: ("GND", "power_in"),
}

# The stock land pattern removes exactly these positions.
KEY_PINS = set(range(59, 67))
PCIe = ("PER", "PET")


def is_pcie(name: str) -> bool:
    return name.startswith(PCIe)


def unit_block(name: str, left: list[int], right: list[int]) -> str:
    body_w = 30.48
    per_side = max(len(left), len(right))
    body_h = per_side * 2.54 + 5.08
    pin_len = 3.81
    top = (per_side - 1) * 2.54 / 2

    out: list[str] = []
    a = out.append
    a(f'\t\t(symbol "{name}_1_1"')
    a("\t\t\t(rectangle")
    a(f"\t\t\t\t(start {-body_w / 2:g} {-body_h / 2:g})")
    a(f"\t\t\t\t(end {body_w / 2:g} {body_h / 2:g})")
    a("\t\t\t\t(stroke (width 0.254) (type default))")
    a("\t\t\t\t(fill (type background))")
    a("\t\t\t)")
    for side, group in ((0, left), (1, right)):
        for i, num in enumerate(group):
            pin_name, pin_type = PINS[num]
            y = top - i * 2.54
            if side == 0:
                x, angle = -body_w / 2 - pin_len, 0
            else:
                x, angle = body_w / 2 + pin_len, 180
            a(f"\t\t\t(pin {pin_type} line")
            a(f"\t\t\t\t(at {x:g} {y:g} {angle})")
            a(f"\t\t\t\t(length {pin_len:g})")
            a(f'\t\t\t\t(name "{esc(pin_name)}"')
            a("\t\t\t\t\t(effects (font (size 1.27 1.27)))")
            a("\t\t\t\t)")
            a(f'\t\t\t\t(number "{num}"')
            a("\t\t\t\t\t(effects (font (size 1.27 1.27)))")
            a("\t\t\t\t)")
            a("\t\t\t)")
    a("\t\t)")
    return "\n".join(out)


def symbol() -> str:
    # Right-hand side: the four PCIe lanes plus the post-key control pins.
    right = [n for n, (nm, _) in PINS.items() if is_pcie(nm) or n >= 67]
    left = [n for n in PINS if n not in right]

    out: list[str] = []
    a = out.append
    a('\t(symbol "M2_M_KEY"')
    a("\t\t(pin_names (offset 1.016))")
    a("\t\t(exclude_from_sim no)")
    a("\t\t(in_bom yes)")
    a("\t\t(on_board yes)")
    a("\t\t(in_pos_files yes)")
    a("\t\t(duplicate_pin_numbers_are_jumpers no)")
    a(symbol_property_block("Reference", "J", 0, 0, justify="left"))
    a(symbol_property_block("Value", "M2_M_KEY", 0, -2.54))
    a(symbol_property_block("Footprint", "Connector_PCBEdge:M.2_2280-xx-M", 0, 0, hide=True))
    a(symbol_property_block("Datasheet", "https://www.pcisig.com/specifications/m2", 0, 0, hide=True))
    a(
        symbol_property_block(
            "Description",
            "PROVISIONAL M.2 Key-M card-edge connector, card-side view. "
            "67 contacts (positions 59-66 are the key notch).",
            0,
            0,
            hide=True,
        )
    )
    a(unit_block("M2_M_KEY", left, right))
    a("\t)")
    return "\n".join(out)


def main() -> None:
    assert set(PINS) | KEY_PINS == set(range(1, 76))
    assert not (set(PINS) & KEY_PINS)
    text = (
        "(kicad_symbol_lib\n"
        "\t(version 20251024)\n"
        '\t(generator "pcie_hw_accelerator/gen_m2_connector.py")\n'
        '\t(generator_version "10.0")\n'
        + symbol()
        + "\n)\n"
    )
    write_if_changed(OUT, text)
    print(f"M.2 Key-M symbol: {len(PINS)} contacts, key notch {sorted(KEY_PINS)}")


if __name__ == "__main__":
    main()
