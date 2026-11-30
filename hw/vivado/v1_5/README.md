# Vivado 2026.2 — AU7P v1.5 (PCIe + x16 DDR4) project

This directory holds the reproducible sources for the v1.5 Vivado project
(AU7P + 1x x16 DDR4 interim fallback).

## Contents

- `create_au7p_ddr4_project.tcl` — recreates the project from scratch.
- `au7p_ddr4_top.v` — top-level RTL stub (PCIe + DDR4 MIG, tied off).
- `au7p_ddr4.xdc` — pin/timing constraints (placeholders).
- `README.md` — this file.

## Prerequisites

Same as `hw/vivado/README.md`: Vivado 2026.2, BASIC licence.

## Recreate the project

```sh
source /opt/Xilinx/2026.2/2026.2/Vivado/settings64.sh
export XILINXD_LICENSE_FILE="$HOME/.Xilinx/Xilinx.lic"
vivado -mode batch -nojournal -nolog \
       -source hw/vivado/v1_5/create_au7p_ddr4_project.tcl
```

Project created at `~/vivado_projects/au7p_ddr4/au7p_ddr4.xpr`.

## DDR4 MIG configuration

- IP: `xilinx.com:ip:ddr4:2.2`
- Memory part: `MT40A256M16GE-083E` (Micron, 4 Gb, x16, 2400 MT/s) —
  closest supported equivalent to the selected ISSI `IS43QR16256B-083RBL`.
  The ISSI part is not in the MIG's predefined list; verify timing against
  the ISSI datasheet before population.
- Data width: 16 (x16)
- AXI data width: 128
- Burst length: 8 (BL8)

## Next steps

1. Instantiate the MIG in the top module (currently ports are tied off) — DONE.
   The MIG (ddr4_0) is instantiated with physical pins connected and app
   interface tied off for the skeleton.
2. Run I/O planning for the DDR4 interface (MIG handles most pins; verify
   against the 96-ball FBGA pinout).
3. Synthesise and check timing — DONE (synth_design Complete!).
4. Verify DS931 rate limit for the AU7P speed grade.

Target part: `xcau7p-sbvc484-2-i` (AU7P, SBVC484, speed grade -2,
industrial).  Same FPGA as v1; only the memory subsystem changes.
