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

1. **I/O planning** — DONE: `docs/IO_PLANNING.md` documents the M.2 edge
   pin mapping, I/O bank plan, and blockers.  Vivado `place_ports` has
   auto-assigned all user I/O to banks 84/85/65 (assignments in
   `constraints/au7p_pcie.xdc`).  Implementation (place & route) now
   succeeds (route_design Complete!, 100%) with ext_sys_clk_bufg=true.
   Timing met: WNS=6.769 ns, "All user specified timing constraints are met."
   Remaining: assign sys_clk_p/n (refclk) to M.2 edge pins for production.
2. **HyperRAM controller** — DONE: `src/hyperram_ctrl.v` with single/burst
   16-bit read/write, configurable initial latency, RWDS-driven refresh,
   IDDR/ODDR skeleton (`USE_IDDR_ODDR`) verified to synthesize for AU7P, and
   testbenches (`tb/tb_hyperram_ctrl.v`, `tb/tb_hyperram_ddr.v`) that
   compile and run.  Needs: production timing closure.
3. **v2 still gated** — AMD CMVB529 per-pin file, Vivado XCSU65P/CMVB529
   part support, exact OPN, FAE bitstream access.

Target part: `xcau7p-sbvc484-2-i` (AU7P, SBVC484, speed grade -2,
industrial).  Vivado 2026.2 has no XCSU65P/CMVB529 support, so this project
is AU7P-only.