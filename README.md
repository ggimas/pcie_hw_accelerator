# PCIe HW Accelerator

A host-driven M.2 PCIe Gen3 x4 accelerator card for spiking neural network
(SNN) inference and STDP learning.

> **Status: work in progress.** This is a design exploration. No board has been
> fabricated, no design here is frozen, and nothing in this repository should be
> used to build hardware.

## What it is

The host PC keeps the operating system, the Python tooling, the driver and the
NVMe checkpoint store. The M.2 2280 card runs the SNN timestep loop for both
inference and STDP learning, and is reached over PCIe Gen3 x4 (XDMA).

The card carries an AMD UltraScale+ FPGA and a local memory device. The FPGA
holds the per-timestep neuron and synapse state in local memory; the host
streams inputs and weights and periodically snapshots state to NVMe.

The card is workload-agnostic: it runs a generic SNN timestep loop. A concrete
example application will be documented separately.

The card under development is a **generic PCIe Gen3 x4 endpoint**, not tied to a
proprietary host interface. Several cards can be installed on inexpensive COTS
carrier cards (for example a quad-M.2 adapter), where each card enumerates as
its own independent PCIe endpoint. That allows more than one SNN to be
accelerated independently and in parallel on a single host.

## Variants explored

Three hardware variants are being carried in parallel; they differ in FPGA
package and memory technology.

| Variant | FPGA | Memory | KiCad project | Role |
|---|---|---|---|---|
| v1 | AU7P (SBVC484) | 2 x 512 Mb HyperRAM | `hw/project/v1_au7p` | Baseline architecture |
| v1.5 | AU7P (SBVC484) | 1 x x16 DDR4 | `hw/project/v1_5_ddr4` | Interim fallback |
| v2 | SU65P (CMVB529) | 1 x x16 LPDDR4 + reserved DNP channel | `hw/project/v2_su65p` | Preferred long-term target |

The variants are alternatives, not a product line. v1.5 exists as a fallback
while the HyperRAM interface is being characterized, and v2 is provisional: it
depends on AMD package pin data and Vivado support that are not finalized yet.

## Design flow

The hardware sources are generated rather than hand-drawn. Python scripts in
`hw/scripts/` build the KiCad 10 projects; footprints and symbols are stock or
script-generated. The FPGA side (PCIe endpoint, HyperRAM DDR controller,
testbenches) is a Vivado 2026.2 project in `hw/vivado/`.

Nothing is a frozen design: the board outline comes from the stock M.2
footprint, net classes and stackup are planning placeholders, and the boards are
not routed.

## Repository layout

| Path | Contents |
|---|---|
| `hw/scripts/` | KiCad generators and verification (Python 3, no third-party deps) |
| `hw/lib/` | project-local symbols/footprints and pin/ball reports |
| `hw/project/` | KiCad 10 projects for v1, v1.5 and v2; see `BUILD_MATRIX.md` |
| `hw/vivado/` | FPGA project, PCIe endpoint, HyperRAM controller, testbenches |
| `docs/` | I/O planning and CAD provenance notes |

Vendor source files (AMD pinout spreadsheets, datasheet PDFs, ECAD models) are
deliberately not committed; `hw/README.md` explains how to supply them locally.

## Status and limitations

- Work in progress; files change without notice.
- Provisional parts and placeholder footprints are marked in the sources.
- Some files reference a detailed specification (`SPEC.md`) that is kept out of
  this repository.
- No warranty; use at your own risk.

## License

No license has been chosen yet; all rights are reserved for now. Some footprint
files are derived from KiCad's stock library (CC-BY-SA 4.0) and keep that
notice.
