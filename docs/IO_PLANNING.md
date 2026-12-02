# I/O planning — AU7P PCIe M.2 board (SPEC §1.19.1)

This document records the I/O planning for the AU7P (XCAU7P-SBVC484-2-I)
board.  It is a **planning document**, not a frozen pinout: every FPGA ball
assignment below is marked `TBD` until the PCB routing is complete.

## 1. M.2 M-key edge connector (standardised pins)

Source: PCI-SIG M.2 (NGFF) Electromechanical Specification, Key M.  Verified
on 2026-12-01 against the stock `Connector_PCBEdge:M.2_2280-xx-M` footprint:
the key removes **positions 59-66**, so a Key-M card has 67 contacts, not 75.

Signal names follow the specification and are written from the **host**
point of view.  On the card (this board) that means:

* `PERn/p` are **card transmit** (host receive) -> FPGA `MGTHTXP/N`.
* `PETn/p` are **card receive** (host transmit) -> FPGA `MGTHRXP/N`.

| M.2 pin | Signal | Direction (card) | Notes |
|---:|---|---|---|
| 1,3,9,15,21,27,33,39,45,51,57,71,73,75 | GND | — | |
| 2,4,12,14,16,18,70,72,74 | 3.3V | power in | M.2 3V3 supply |
| 5 | PERn3 | output | card TX lane 3 − -> FPGA `MGTHTXN3` |
| 7 | PERp3 | output | card TX lane 3 + -> FPGA `MGTHTXP3` |
| 11 | PETn3 | input | card RX lane 3 − <- FPGA `MGTHRXN3` |
| 13 | PETp3 | input | card RX lane 3 + <- FPGA `MGTHRXP3` |
| 17 | PERn2 | output | card TX lane 2 − -> FPGA `MGTHTXN2` |
| 19 | PERp2 | output | card TX lane 2 + -> FPGA `MGTHTXP2` |
| 23 | PETn2 | input | card RX lane 2 − <- FPGA `MGTHRXN2` |
| 25 | PETp2 | input | card RX lane 2 + <- FPGA `MGTHRXP2` |
| 29 | PERn1 | output | card TX lane 1 − -> FPGA `MGTHTXN1` |
| 31 | PERp1 | output | card TX lane 1 + -> FPGA `MGTHTXP1` |
| 35 | PETn1 | input | card RX lane 1 − <- FPGA `MGTHRXN1` |
| 37 | PETp1 | input | card RX lane 1 + <- FPGA `MGTHRXP1` |
| 41 | PERn0 | output | card TX lane 0 − -> FPGA `MGTHTXN0` |
| 43 | PERp0 | output | card TX lane 0 + -> FPGA `MGTHTXP0` |
| 47 | PETn0 | input | card RX lane 0 − <- FPGA `MGTHRXN0` |
| 49 | PETp0 | input | card RX lane 0 + <- FPGA `MGTHRXP0` |
| 50 | PERST# | input | active low reset from host |
| 52 | CLKREQ# | output | tied low on the card so the host keeps REFCLK on |
| 53 | REFCLKn | input | 100 MHz reference clock − |
| 55 | REFCLKp | input | 100 MHz reference clock + |
| 54 | PEWAKE# | output | not used (NC) |
| 59-66 | — | — | **key notch, no contacts** |
| 56,58,67 | NC | — | |
| 68 | SUSCLK | input | 32.768 kHz, not used |
| 69 | PEDET | input | leave open for a PCIe module |
| 38 | DEVSLP | input | not used |
| 10 | LED_1# | output | not used |
| 40,42,44 | SMB_CLK / SMB_DATA / ALERT# | — | not used |

The first revision of this table put PCIe lanes on pins 59-66, which do not
exist on a Key-M card edge.  Corrected 2026-12-01; the generator
`hw/scripts/gen_m2_connector.py` now encodes the verified map, and the
generated schematic connects those pins.

**REFCLK** is pins 53/55 on a Key-M socket (not 49/51 — those are `PETn0` and
`GND`).  For PCIe Gen3 x4 the reference is 100 MHz ±300 ppm.

## 2. FPGA I/O bank plan (AU7P / SBVC484)

| Bank | Type | VCCO | Count | Assigned to |
|---|---|---:|---:|---|
| 65 | HP | 1.8 V | 52 | HyperRAM 0/1 buses (DDR-capable) + PCIe control |
| 66 | HP | 1.8 V | 54 | PCIe control (remaining) / spare |
| 84 | HD | 1.8 V | 24 | spare — DDR not supported here (see note) |
| 85 | HD | 1.8 V | 24 | spare — DDR not supported here (see note) |
| 86 | HD | 3.3 V | 24 | QSPI flash + JTAG |
| 104 | HD | 3.3 V | 26 | (spare) |
| 105 | HD | 3.3 V | 26 | (spare) |
| 106 | HD | 3.3 V | 26 | (spare) |
| 124 | GTH | — | 4 lanes | PCIe Gen3 x4 (GTH quads, dedicated pins) |

**Rationale:**
- PCIe GTH lanes use bank 124 (4 quads) — dedicated, no I/O planning needed.
- HyperRAM interfaces were planned on HD banks 84/85 at **1.8 V** (the
  `S80KS5122GABHI020` is a 1.8 V HyperBus part), but **that is not viable for
  DDR**.  Verified 2026-12-02 (`SPEC.md` §1.19.8,
  `hw/vivado/check_bank84_place.tcl`): a bidirectional pad using `IDDRE1` +
  `ODDRE1`/`OSERDESE3` is only legal in HP I/O banks (UG861 "Bidirectional
  Support by I/O Bank").  On AU7P HD banks the placer places the cells but
  `report_route_status` reports `Invalid Programming for Sites: HDIOLOGIC_*`
  and 52 nets go unrouted (`route_design Complete, Failed Nets!`).  HD banks
  also expose no `IDELAY`/`ODELAY` sites on this device.  The HyperRAM bus
  therefore moves to the HP banks 65/66, which is what `SPEC.md` §1.13
  already required.  The `LVCMOS18` standard (fixed 2026-12-02) stays correct
  for the 1.8 V part.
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
are independent.  They must live in **HP** banks (65/66), not the HD banks
84/85 originally proposed: see the DDR limitation above and `SPEC.md`
§1.19.8.  Each HP bank has ~52 pins, so both 13-pin buses fit in one bank and
still leave room for the PCIe control signals.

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

### HyperRAM 0 (bank 84, should be LVCMOS18)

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

### HyperRAM 1 (bank 85, should be LVCMOS18)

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

The XDC is still a template in the sense that the HyperRAM I/O standard is
wrong (LVCMOS33 instead of LVCMOS18) and `sys_clk_p/n` is unassigned, but
place & route has already completed for the current constraints (WNS 6.769 ns
on 2026-11-30).  Changing the HyperRAM banks to 1.8 V requires re-running
synthesis, implementation and timing.