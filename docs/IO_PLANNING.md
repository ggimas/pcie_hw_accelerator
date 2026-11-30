# I/O planning — AU7P PCIe M.2 board (SPEC §1.19.1)

This document records the I/O planning for the AU7P (XCAU7P-SBVC484-2-I)
board.  It is a **planning document**, not a frozen pinout: every FPGA ball
assignment below is marked `TBD` until the PCB routing is complete.

## 1. M.2 M-key edge connector (standardised pins)

Source: PCI-SIG M.2 (NGFF) Electromechanical Specification Rev 1.0,
Section 5 "Module Pin Assignments (M Key)".  These pin numbers are fixed by
the standard and do not depend on the FPGA or the PCB routing.

| M.2 pin | Signal | Direction (card) | Notes |
|---:|---|---|---|
| 1 | GND | — | |
| 2 | 3.3V | power in | M.2 3V3 supply |
| 3 | GND | — | |
| 4 | 3.3V | power in | |
| 5 | PERST# | input | Active low; PCIe reset from host |
| 6 | (reserved) | — | |
| 7 | GND | — | |
| 8 | (reserved) | — | |
| 9 | GND | — | |
| 10 | (reserved) | — | |
| 11 | GND | — | |
| 12-20 | (reserved / SMBus / etc.) | — | Not used by this design |
| 21 | GND | — | |
| 22 | (reserved) | — | |
| 23 | PETp0 | output | PCIe TX lane 0 + |
| 24 | (reserved) | — | |
| 25 | PETn0 | output | PCIe TX lane 0 − |
| 26 | (reserved) | — | |
| 27 | GND | — | |
| 28 | (reserved) | — | |
| 29 | PERp0 | input | PCIe RX lane 0 + |
| 30 | (reserved) | — | |
| 31 | PERn0 | input | PCIe RX lane 0 − |
| 32 | (reserved) | — | |
| 33 | GND | — | |
| 34 | (reserved) | — | |
| 35 | PETp1 | output | PCIe TX lane 1 + |
| 36 | (reserved) | — | |
| 37 | PETn1 | output | PCIe TX lane 1 − |
| 38 | (reserved) | — | |
| 39 | GND | — | |
| 40 | (reserved) | — | |
| 41 | PERp1 | input | PCIe RX lane 1 + |
| 42 | (reserved) | — | |
| 43 | PERn1 | input | PCIe RX lane 1 − |
| 44 | (reserved) | — | |
| 45 | GND | — | |
| 46 | (reserved) | — | |
| 47 | PETp2 | output | PCIe TX lane 2 + |
| 48 | (reserved) | — | |
| 49 | PETn2 | output | PCIe TX lane 2 − |
| 50 | (reserved) | — | |
| 51 | GND | — | |
| 52 | (reserved) | — | |
| 53 | PERp2 | input | PCIe RX lane 2 + |
| 54 | (reserved) | — | |
| 55 | PERn2 | input | PCIe RX lane 2 − |
| 56 | (reserved) | — | |
| 57 | GND | — | |
| 58 | (reserved) | — | |
| 59 | PETp3 | output | PCIe TX lane 3 + |
| 60 | (reserved) | — | |
| 61 | PETn3 | output | PCIe TX lane 3 − |
| 62 | (reserved) | — | |
| 63 | GND | — | |
| 64 | (reserved) | — | |
| 65 | PERp3 | input | PCIe RX lane 3 + |
| 66 | (reserved) | — | |
| 67 | PERn3 | input | PCIe RX lane 3 − |
| 68 | (reserved) | — | |
| 69 | GND | — | |
| 70 | (reserved) | — | |
| 71 | GND | — | |
| 72 | (reserved) | — | |
| 73 | GND | — | |
| 74 | (reserved) | — | |
| 75 | (reserved) | — | |

**Note:** REFCLK (100 MHz differential) is on pins 49/51 in some M.2 keyings
and 12/14 or 43/45 in others depending on the carrier.  The carrier's
schematic must be checked.  For PCIe Gen3 x4, the REFCLK is 100 MHz ±300 ppm.

## 2. FPGA I/O bank plan (AU7P / SBVC484)

| Bank | Type | VCCO | Count | Assigned to |
|---|---|---:|---:|---|
| 65 | HP | 1.8 V | 52 | PCIe control (PERST#, status LED, QSPI) |
| 66 | HP | 1.8 V | 54 | PCIe control (remaining) |
| 84 | HD | 3.3 V | 24 | HyperRAM 0 (CS, CK, CK#, DQ, RWDS, RESET#) |
| 85 | HD | 3.3 V | 24 | HyperRAM 1 (CS, CK, CK#, DQ, RWDS, RESET#) |
| 86 | HD | 3.3 V | 24 | QSPI flash + JTAG |
| 104 | HD | 3.3 V | 26 | (spare) |
| 105 | HD | 3.3 V | 26 | (spare) |
| 106 | HD | 3.3 V | 26 | (spare) |
| 124 | GTH | — | 4 lanes | PCIe Gen3 x4 (GTH quads, dedicated pins) |

**Rationale:**
- PCIe GTH lanes use bank 124 (4 quads) — dedicated, no I/O planning needed.
- HyperRAM interfaces use HD banks 84/85 (3.3 V) for the 8-bit DDR data bus.
  HD banks support up to 200 MHz DDR (400 Mbps) which covers HyperRAM's
  200 MHz CK (400 Mbps DDR).
- PCIe control signals (PERST#, status, etc.) use HP banks 65/66 (1.8 V,
  LVCMOS18) for speed and voltage compatibility with the PCIe hard block.
- QSPI config flash and JTAG use HD bank 86.

## 3. HyperRAM interface requirements

Each HyperRAM site (24-ball 6x8 mm, 5x5 grid at 1.0 mm pitch) needs:

| Signal | Width | Direction (FPGA) | Notes |
|---|---:|---|---|
| CS# | 1 | output | Active low chip select |
| CK | 1 | output | Clock (100-200 MHz) |
| CK# | 1 | output | Inverted clock |
| DQ | 8 | inout | Data (DDR) |
| RWDS | 1 | inout | Read/write data strobe |
| RESET# | 1 | output | Active low reset |

Total: 13 pins per HyperRAM (12 I/O + VDD/VSS power).  Both sites (U2, U3)
are independent and can share a bank if pin count allows, but separate banks
(84, 85) are preferred for timing.

## 4. Pin assignment status

| Signal group | Status | Blocker |
|---|---|---|
| PCIe GTH lanes (TX/RX) | TBD | Board routing determines which GTH quad |
| PCIe refclk (100 MHz) | TBD | Carrier schematic + board routing |
| PERST# | TBD | Board routing |
| HyperRAM 0 | TBD | Board routing to U2 |
| HyperRAM 1 | TBD | Board routing to U3 |
| QSPI flash | TBD | Board routing |
| JTAG | TBD | Board routing |
| Status LED | TBD | Board routing |

**No FPGA ball has been assigned yet.**  All assignments are TBD until the
PCB routing is complete.  The XDC file (`hw/vivado/constraints/au7p_pcie.xdc`)
contains placeholders.

## 5. XDC template

See `hw/vivado/constraints/au7p_pcie.xdc` for the constraint file.  The
template includes:
- 100 MHz clock constraint on the refclk port
- Placeholder PACKAGE_PIN constraints for all signal groups
- IOSTANDARD assignments (LVCMOS18 for HP, LVCMOS33 for HD)
- Notes on which constraints are mandatory vs. optional

## 7. Auto-placed pin assignments (Vivado place_ports)

On 2026-11-30, Vivado's `place_ports` was run on the AU7P synthesized design.
All user I/O was auto-placed into the designated banks.  These assignments are
in `hw/vivado/constraints/au7p_pcie.xdc`.

### HyperRAM 0 (bank 84, LVCMOS33)

| Port | Pin |
|---|---|
| hr0_ck | V6 |
| hr0_ck_n | W6 |
| hr0_cs_n | V7 |
| hr0_dq[0] | U9 |
| hr0_dq[1] | U8 |
| hr0_dq[2] | U10 |
| hr0_dq[3] | V10 |
| hr0_dq[4] | V9 |
| hr0_dq[5] | W9 |
| hr0_dq[6] | W8 |
| hr0_dq[7] | Y8 |
| hr0_reset_n | W7 |
| hr0_rwds | Y6 |

### HyperRAM 1 (bank 85, LVCMOS33)

| Port | Pin |
|---|---|
| hr1_ck | T15 |
| hr1_ck_n | U15 |
| hr1_cs_n | U14 |
| hr1_dq[0] | U12 |
| hr1_dq[1] | U13 |
| hr1_dq[2] | V11 |
| hr1_dq[3] | W11 |
| hr1_dq[4] | V12 |
| hr1_dq[5] | W12 |
| hr1_dq[6] | V14 |
| hr1_dq[7] | W14 |
| hr1_reset_n | V15 |
| hr1_rwds | W13 |

### PCIe control (bank 65, LVCMOS18)

| Port | Pin |
|---|---|
| perst_n | G19 |
| status_led | F20 |

### Still TBD

- `sys_clk_p/n` (100 MHz refclk): package pins depend on board routing to the
  M.2 edge connector.  Assign manually after routing.
- PCIe GTH lanes: handled by the pcie4c_0 IP (dedicated pins, no manual
  assignment needed).
- QSPI flash and JTAG: not yet assigned (bank 86 reserved).

### Still to do (blocks implementation)

1. **PCB routing** — the board must be routed (or at least the critical nets
   assigned to FPGA balls) before pin assignments can be frozen.
2. **I/O bank voltage plan** — confirm VCCO for each bank matches the
   interface voltage (1.8 V for HP, 3.3 V for HD).
3. **GTH quad selection** — the PCIe lanes must use a specific GTH quad on
   bank 124; the quad's refclk pin determines the REFCLK assignment.
4. **HyperRAM placement** — the HyperRAM BGAs must be placed close to the
   FPGA to keep trace lengths short; the specific balls depend on the
   placement.
5. **Timing closure** — after pin assignment, run implementation and check
   WNS/TNS.  The PCIe IP's internal timing is the critical path.

Until these are done, the XDC remains a template and implementation
(place & route) cannot succeed.