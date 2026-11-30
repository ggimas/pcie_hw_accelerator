# `hw/` — PCB/ECAD readiness (SPEC §1.19)

Nothing in this directory is a frozen design.  It is the KiCad 10 groundwork
that can be started before AMD supplies the exact SU65P/CMVB529 pinout and
before the exact LPDDR4 part is chosen.

## Layout

```
hw/
  scripts/          generators + verification (Python 3, no third-party deps)
  lib/
    pcie_local.pretty/        project-local footprints (AU7P, CMVB529 placeholder, LPDDR4)
    pcie_local.kicad_symdir/  project-local symbols (AU7P, LPDDR4)
    data/                     machine-readable pin/ball reports (committable)
  project/
    v1_au7p/                  KiCad project: AU7P + 2x HyperRAM
    v2_su65p/                 KiCad project: SU65P placeholder + x16 LPDDR4
    BUILD_MATRIX.md
  vendor/                     AMD/ISSI source files (GITIGNORED - see below)
```

## Provenance and what is committable

- `lib/pcie_local.pretty/XCAU7P_SBVC484.kicad_mod` and the matching symbol are
  generated from AMD's public `usaall.zip` pinout plus UG575 v1.23.  They are
  **vendor-derived and are gitignored**: regenerate them locally with
  `gen_au7p.py --csv hw/vendor/xcau7psbvc484pkg.csv`.  Do not redistribute
  AMD proprietary pinout data in the public spec repo.
- `lib/pcie_local.pretty/XCSU65P_CMVB529_PROVISIONAL.kicad_mod` is a
  mechanical placeholder built from DS890/DS930/UG575.  It is committable
  because it contains no AMD per-pin data, but it is marked provisional and
  must not be routed.
- `lib/pcie_local.pretty/LPDDR4_x16_...kicad_mod` and the matching symbol are
  derived from the public ISSI datasheet (Rev. A2) and a stock KiCad land
  pattern (CC-BY-SA 4.0).  Committable, but provisional until the ordered part
  is frozen.
- `vendor/` is entirely gitignored.  Obtain `xcau7psbvc484pkg.csv` and
  `lpddr4-issi.pdf` from the manufacturers' public pages and place them there.
- `lib/data/` reports are committable.

## FreeRouting (preliminary routing)

FreeRouting v2.6.0 is installed at `~/.local/share/freerouting/freerouting.jar`.
A minimal routing-test board (`hw/project/routing_test/routing_test.kicad_pcb`)
with 11 nets connecting the FPGA to a HyperRAM is provided for escape-routing
feasibility testing.

Workflow:
1. Open `routing_test.kicad_pcb` in KiCad PCB editor.
2. File → Export → Specctra DSN → save as `routing_test.dsn`.
3. Run: `java -jar ~/.local/share/freerouting/freerouting.jar -de routing_test.dsn -do routing_test.ses -mp 100`
4. In KiCad: File → Import → Specctra Session → select `routing_test.ses`.
5. Review routing results and layer usage.

Note: the real boards have no nets (no schematic captured yet), so
FreeRouting cannot route them. The routing-test board is a minimal surrogate
for BGA escape feasibility only.

1. KiCad skeleton: done (two projects, M.2 2280 outline, placement, reserved
   areas, net classes, DRC rules).
2. AU7P CAD from AMD pinout: done, validated with `kicad-cli`.
3. SU65P/CMVB529 placeholder: done, footprint only, excluded from routing.
4. x16 LPDDR4 symbol + land-pattern check: done, 200 balls verified.
5. Second channel DNP: done, U3 in v2 is DNP and excluded from BOM/position.
6. Vivado 2026.2: not run here - no licence installed; v2 pin constraints
   pending AMD package support.  See SPEC §1.17-§1.18.
7. Supplier/aggregator ECAD check: recorded in `docs/CAD_SOURCES.md`.

Nothing here is approved for fabrication.
