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

1. Run Vivado I/O planning / pin assignment for the M.2 edge connector and
   the HyperRAM sites; fill in `constraints/au7p_pcie.xdc`.
2. ~~Instantiate the PCIe Gen3 x4 endpoint IP~~ — DONE: `pcie4c_uscale_plus`
   (Gen3, x4, endpoint, BAR0 256 KB, MSI 4 vectors) is instantiated in
   `src/au7p_pcie_top.v` and synthesises cleanly.
3. Add the HyperRAM controller RTL (or MIG for the v1.5 DDR4 variant).
4. Synthesise and check timing; resolve any licence-gated features (none
   expected on BASIC for this flow).
5. Generate the bitstream only after the part, speed grade and FAE access are
   confirmed (§1.18).  Do not generate a bitstream for an ES device without
   AMD's approval.

Target part: `xcau7p-sbvc484-2-i` (AU7P, SBVC484, speed grade -2,
industrial).  Vivado 2026.2 has no XCSU65P/CMVB529 support, so this project
is AU7P-only.