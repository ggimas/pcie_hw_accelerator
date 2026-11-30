#!/usr/bin/env python3
"""Generate a v1 schematic with HyperRAM symbols placed and nets labeled.

This is a starting point, not a complete schematic.  The FPGA symbol
(484 balls) is referenced by net label but not instantiated, because
full 484-pin wiring is best done in the KiCad GUI.  The HyperRAM symbols
are placed with all 24 pins labeled with their net names, matching the
auto-placed ball assignments in constraints/au7p_pcie.xdc.

Run: python3 hw/scripts/gen_v1_schematic.py
"""
from pathlib import Path
import sys, uuid
sys.path.insert(0, str(Path(__file__).parent))
from kicad_common import emit_sexpr, esc, uid, write_if_changed

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "lib"
OUT = HERE.parent / "project" / "v1_au7p" / "pcie_snn_v1.kicad_sch"
HR_SYM = LIB / "pcie_local.kicad_symdir" / "HyperRAM_S80KS5122.kicad_sym"

# Net names for HyperRAM 0 (matching XDC auto-placement)
HR0_NETS = {
    "A2": "HR0_RFU1", "A3": "HR0_CS_N", "A4": "HR0_RESET_N", "A5": "HR0_RFU2",
    "B1": "HR0_CK_N", "B2": "HR0_CK", "B3": "GND", "B4": "VCC_1V8", "B5": "HR0_RFU3",
    "C1": "GND", "C2": "HR0_RFU4", "C3": "HR0_RWDS", "C4": "HR0_DQ2", "C5": "HR0_RFU5",
    "D1": "VCC_1V8", "D2": "HR0_DQ1", "D3": "HR0_DQ0", "D4": "HR0_DQ3", "D5": "HR0_DQ4",
    "E1": "HR0_DQ7", "E2": "HR0_DQ6", "E3": "VCC_1V8", "E4": "HR0_DQ5", "E5": "GND",
}

HR1_NETS = {
    "A2": "HR1_RFU1", "A3": "HR1_CS_N", "A4": "HR1_RESET_N", "A5": "HR1_RFU2",
    "B1": "HR1_CK_N", "B2": "HR1_CK", "B3": "GND", "B4": "VCC_1V8", "B5": "HR1_RFU3",
    "C1": "GND", "C2": "HR1_RFU4", "C3": "HR1_RWDS", "C4": "HR1_DQ2", "C5": "HR1_RFU5",
    "D1": "VCC_1V8", "D2": "HR1_DQ1", "D3": "HR1_DQ0", "D4": "HR1_DQ3", "D5": "HR1_DQ4",
    "E1": "HR1_DQ7", "E2": "HR1_DQ6", "E3": "VCC_1V8", "E4": "HR1_DQ5", "E5": "GND",
}

# FPGA ball -> net name mapping (from XDC auto-placement)
FPGA_NETS = {
    # HyperRAM 0
    "V7": "HR0_CS_N", "V6": "HR0_CK", "W6": "HR0_CK_N", "Y6": "HR0_RWDS",
    "W7": "HR0_RESET_N", "U9": "HR0_DQ0", "U8": "HR0_DQ1", "U10": "HR0_DQ2",
    "V10": "HR0_DQ3", "V9": "HR0_DQ4", "W9": "HR0_DQ5", "W8": "HR0_DQ6",
    "Y8": "HR0_DQ7",
    # HyperRAM 1
    "U14": "HR1_CS_N", "T15": "HR1_CK", "U15": "HR1_CK_N", "W13": "HR1_RWDS",
    "V15": "HR1_RESET_N", "U12": "HR1_DQ0", "U13": "HR1_DQ1", "V11": "HR1_DQ2",
    "W11": "HR1_DQ3", "V12": "HR1_DQ4", "W12": "HR1_DQ5", "V14": "HR1_DQ6",
    "W14": "HR1_DQ7",
    # PCIe control
    "G19": "PERST_N", "F20": "STATUS_LED",
}

def main():
    # Read the HyperRAM symbol definition
    sym_lib_content = HR_SYM.read_text()
    # Extract just the symbol block
    start = sym_lib_content.find('(symbol "HyperRAM_S80KS5122"')
    depth = 0
    for idx, c in enumerate(sym_lib_content[start:], start):
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
            if depth == 0:
                sym_block = sym_lib_content[start:idx+1]
                break

    # Build the schematic
    root_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, "v1_schematic"))

    parts = [
        "(kicad_sch",
        "\t(version 20260306)",
        '\t(generator "gen_v1_schematic.py")',
        '\t(generator_version "10.0")',
        f'\t(uuid "{root_uuid}")',
        '\t(paper "A3")',
        "\t(title_block",
        '\t\t(title "PCIe SNN accelerator v1 - AU7P + 2x HyperRAM (schematic skeleton)")',
        '\t\t(date "2026-12-01")',
        '\t\t(rev "0.1")',
        '\t\t(comment 1 "PROVISIONAL - NOT FOR FABRICATION")',
        '\t\t(comment 2 "HyperRAM symbols placed with net labels. FPGA symbol (484 balls) not instantiated - wire in KiCad GUI.")',
        "\t)",
        "\t(lib_symbols",
        "\t" + sym_block.replace("\n", "\n\t"),
        "\t)",
    ]

    # Place HyperRAM 0 at (50, 50)
    u2_uuid = str(uuid.uuid4())
    parts.append(f'''	(symbol
		(lib_id "pcie_local:HyperRAM_S80KS5122")
		(at 50 50 0)
		(unit 1)
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(dnp no)
		(uuid "{u2_uuid}")
		(property "Reference" "U2"
			(at 50 30 0)
			(effects (font (size 1.27 1.27)))
		)
		(property "Value" "S80KS5122GABHI020"
			(at 50 32 0)
			(effects (font (size 1.27 1.27)))
		)
		(property "Footprint" "pcie_local:HyperRAM_S80KS5122_BGA-24"
			(at 50 50 0)
			(hide yes)
			(effects (font (size 1.27 1.27)))
		)
	)''')

    # Place HyperRAM 1 at (120, 50)
    u3_uuid = str(uuid.uuid4())
    parts.append(f'''	(symbol
		(lib_id "pcie_local:HyperRAM_S80KS5122")
		(at 120 50 0)
		(unit 1)
		(exclude_from_sim no)
		(in_bom yes)
		(on_board yes)
		(dnp no)
		(uuid "{u3_uuid}")
		(property "Reference" "U3"
			(at 120 30 0)
			(effects (font (size 1.27 1.27)))
		)
		(property "Value" "S80KS5122GABHI020"
			(at 120 32 0)
			(effects (font (size 1.27 1.27)))
		)
		(property "Footprint" "pcie_local:HyperRAM_S80KS5122_BGA-24"
			(at 120 50 0)
			(hide yes)
			(effects (font (size 1.27 1.27)))
		)
	)''')

    # Add net labels for HyperRAM 0 pins (left side of U2)
    y = 48
    for ball, net in HR0_NETS.items():
        parts.append(f'''	(label "{net}"
		(at 30 {y} 0)
		(effects (font (size 1.27 1.27)) (justify right bottom))
		(uuid "{uuid.uuid4()}")
	)''')
        y += 2.54

    # Add net labels for HyperRAM 1 pins (left side of U3)
    y = 48
    for ball, net in HR1_NETS.items():
        parts.append(f'''	(label "{net}"
		(at 100 {y} 0)
		(effects (font (size 1.27 1.27)) (justify right bottom))
		(uuid "{uuid.uuid4()}")
	)''')
        y += 2.54

    # Add FPGA ball reference notes
    parts.append('''	(text "FPGA ball assignments (from Vivado place_ports):"
		(at 180 30 0)
		(effects (font (size 1.5 1.5) (bold yes)))
		(uuid "fpga-note-1")
	)''')

    y = 35
    for ball, net in sorted(FPGA_NETS.items()):
        parts.append(f'''	(text "{ball} -> {net}"
		(at 180 {y} 0)
		(effects (font (size 1.0 1.0)))
		(uuid "fpga-note-{ball}")
	)''')
        y += 1.5

    parts.append('''	(text "NOTE: Full schematic wiring (FPGA symbol + M.2 connector + nets)"
		(at 20 170 0)
		(effects (font (size 1.27 1.27) (bold yes)))
		(uuid "note-1")
	)
	(text "is best completed in the KiCad GUI.  This file provides the"
		(at 20 172 0)
		(effects (font (size 1.27 1.27)))
		(uuid "note-2")
	)
	(text "HyperRAM symbols and net labels as a starting point."
		(at 20 174 0)
		(effects (font (size 1.27 1.27)))
		(uuid "note-3")
	)''')

    parts.append('\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)')
    parts.append(")")
    parts.append("")

    text = "\n".join(parts)
    text = "\n".join(line.rstrip() for line in text.split("\n"))
    write_if_changed(OUT, text)

if __name__ == "__main__":
    main()
