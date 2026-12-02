# Vivado 2026.2 — AU7P PCIe Gen3 x4 project

This directory holds the **reproducible sources** for the AU7P Vivado project.
The generated Vivado project itself lives outside the repo (default
`~/vivado_projects/au7p_pcie`) because Vivado projects contain absolute paths
and machine-specific state; they are never committed.

## Contents

- `create_au7p_project.tcl` — recreates the project from scratch.
- `src/au7p_pcie_top.v` — top-level RTL stub (PCIe endpoint + HyperRAM TBD).
- `src/hyperram_ctrl.v` — DDR HyperRAM controller (PROVISIONAL, simulated
  only; see `SPEC.md` §1.19.7).
- `constraints/au7p_pcie.xdc` — pin/timing constraints (HyperRAM banks are
  `LVCMOS18`, PCIe control `LVCMOS18`; `sys_clk_p/n` pins still placeholders).
- `io_plan.tcl` — re-runs `place_ports` and regenerates the XDC.
- `run_sim.sh` — runs the self-checking controller testbench in both I/O
  modes (`beh` and real `IDDR`/`ODDR`).
- `check_hyperram_ddr_synth.tcl` — scratch-project synthesis check that the
  DDR datapath retargets to `IDDRE1` / `OSERDESE3` on AU7P.
- `check_bank84_place.tcl` — place+route check of the datapath in HD bank 84;
  reports `HD_BANK_DDR=UNSUPPORTED` (SPEC.md §1.19.8).
- `check_hp_place.tcl` — positive control: same datapath in HP bank 65;
  must print `HP_BANK_DDR=SUPPORTED` with 0 routing errors.
- `tb/hyperram_model.v` — behavioural S80KS5122 model (CA decode, latency,
  DDR data phase).
- `tb/tb_hyperram_ctrl.v` — self-checking write/read-back testbench.
- `tb/tb_hyperram_ddr.v` — synthesis wrapper with `USE_IDDR_ODDR=1`.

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

The script sets `source_mgmt_mode None` so that the top module stays exactly
the one it names (the default automatic hierarchy update silently repicks a
top, which made the DDR synthesis check elaborate `au7p_pcie_top` by
accident).

## Simulate the HyperRAM controller

```sh
./hw/vivado/run_sim.sh          # both modes
./hw/vivado/run_sim.sh beh      # behavioural IDDR/ODDR only
./hw/vivado/run_sim.sh ddr      # real IDDR/ODDR primitives only
```

Each mode must print `TEST PASSED`; the script exits non-zero otherwise.
Build artefacts go under `$TMPDIR/opencode/hyperram_sim`, so the repo stays
clean.

## Synthesis-check the DDR datapath

```sh
source /opt/Xilinx/2026.2/2026.2/Vivado/settings64.sh
vivado -mode batch -source hw/vivado/check_hyperram_ddr_synth.tcl
```

Must print `DDR_SYNTH IDDRE1=8 OSERDESE3=10` and `DDR_SYNTH PASSED`.
(`IDDRE1` x8 = one per DQ bit; `OSERDESE3` x10 = eight DQ plus CK and CK#.)
`SRTYPE` on these primitives must be `ASYNC` — UltraScale+ only has
`IDDRE1`/`OSERDESE3`, which do not implement a synchronous reset, and a
`SYNC` attribute stops the retarget.

## Next steps (not yet done)

1. **I/O planning** — DONE: `docs/IO_PLANNING.md` documents the M.2 edge
   pin mapping, I/O bank plan, and blockers.  Vivado `place_ports` has
   auto-assigned all user I/O to banks 84/85/65 (assignments in
   `constraints/au7p_pcie.xdc`).  Implementation (place & route) succeeds
   (route_design Complete!, 100%) with ext_sys_clk_bufg=true; the last
   timing figure (WNS=6.769 ns) predates the `LVCMOS18` change and the DDR
   controller.  Remaining: assign `sys_clk_p/n` (refclk) to M.2 edge pins
   for production, and constrain the MMCM-generated `sys_clk_90` /
   `sys_clk_180` once the clocking wrapper exists.
2. **HyperRAM controller** — DONE at the protocol level: 48-bit CA word,
   2× latency from the fixed-latency RWDS indication, DDR write/read,
   `IDDR`/`ODDR` with `ASYNC` reset.  Still open: **read training** (RWDS
   read strobe is not used; the capture phase is fixed), CS#-to-CK tCSS at
   high rates (datasheet table 29 wants 4 ns), and the real `sys_clk_p/n`
   pins.
3. **v2 still gated** — AMD CMVB529 per-pin file, Vivado XCSU65P/CMVB529
   part support, exact OPN, FAE bitstream access.

Target part: `xcau7p-sbvc484-2-i` (AU7P, SBVC484, speed grade -2,
industrial).  Vivado 2026.2 has no XCSU65P/CMVB529 support, so this project
is AU7P-only.
