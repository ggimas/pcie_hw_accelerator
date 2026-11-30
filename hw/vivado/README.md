# Vivado 2026.2 — AU7P PCIe Gen3 x4 project

This directory holds the **reproducible sources** for the AU7P Vivado project.
The generated Vivado project itself lives outside the repo (default
`~/vivado_projects/au7p_pcie`) because Vivado projects contain absolute paths
and machine-specific state; they are never committed.

## Contents

- `create_au7p_project.tcl` — recreates the project from scratch.
- `src/au7p_pcie_top.v` — top-level RTL stub (PCIe + HyperRAM TBD).
- `constraints/au7p_pcie.xdc` — pin/timing constraints (placeholders; filled
  in during I/O planning).
- `README.md` — this file.

## Prerequisites

- Vivado 2026.2 at `/opt/Xilinx/2026.2` (settings sourced from
  `/opt/Xilinx/2026.2/2026.2/Vivado/settings64.sh`).
- A valid BASIC licence at `~/.Xilinx/Xilinx.lic` (installed 2026-11-30,
  valid to 30-nov-2027).  `XILINXD_LICENSE_FILE` is set in `~/.bashrc`.

## Recreate the project

```sh
source /opt/Xilinx/2026.2/2026.2/Vivado/settings64.sh
export XILINXD_LICENSE_FILE="$HOME/.Xilinx/Xilinx.lic"
vivado -mode batch -nojournal -nolog \
       -source hw/vivado/create_au7p_project.tcl
```

The project is created at `~/vivado_projects/au7p_pcie/au7p_pcie.xpr` and can be
opened in the GUI with `vivado ~/vivado_projects/au7p_pcie/au7p_pcie.xpr`.

## Next steps (not yet done)

1. **I/O planning** — document complete (`docs/IO_PLANNING.md`): M.2 edge
   pin mapping, I/O bank plan, HyperRAM interface requirements, and the list
   of blockers.  Actual FPGA ball assignment is blocked on PCB routing.
2. **HyperRAM controller** — DONE: skeleton in `src/hyperram_ctrl.v` with
   single 16-bit read/write, configurable initial latency, and a testbench
   (`tb/tb_hyperram_ctrl.v`) that compiles and runs.  Needs: burst mode,
   full DDR (both edges), RWDS-driven refresh latency, and IDDR/ODDR
   primitives for production timing.
3. **v2 still gated** — AMD CMVB529 per-pin file, Vivado XCSU65P/CMVB529
   part support, exact OPN, FAE bitstream access.

Target part: `xcau7p-sbvc484-2-i` (AU7P, SBVC484, speed grade -2,
industrial).  Vivado 2026.2 has no XCSU65P/CMVB529 support, so this project
is AU7P-only.