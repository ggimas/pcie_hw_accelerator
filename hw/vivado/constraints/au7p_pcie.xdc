# au7p_pcie.xdc
# ---------------------------------------------------------------------------
# Pin and timing constraints for the AU7P (XCAU7P-SBVC484-2-I) PCIe board.
# Placeholders only: lane/refclk/PERST locations are filled in during I/O
# planning (SPEC 1.19.1).  Do not fabricate from this file.
#
# NOTE: full implementation (place & route) of the pcie4c_0 IP requires the
# GTH transceiver and refclk pins to be assigned (they are dedicated pins that
# cannot be auto-placed without constraints).  Synthesis passes cleanly; routing
# fails until I/O planning is complete.  This is expected at the skeleton stage.
#
# Full I/O plan: docs/IO_PLANNING.md
# ---------------------------------------------------------------------------

# PCIe 100 MHz reference clock (differential) from the M.2 edge connector.
# set_property PACKAGE_PIN <PIN> [get_ports sys_clk_p]
# set_property PACKAGE_PIN <PIN> [get_ports sys_clk_n]
# set_property IOSTANDARD  LVDS [get_ports {sys_clk_p sys_clk_n}]
create_clock -period 10.000 -name sys_clk [get_ports sys_clk_p]

# PERST# (active low) from the M.2 edge connector.
# set_property PACKAGE_PIN <PIN> [get_ports sys_rst_n]
# set_property IOSTANDARD  LVCMOS18 [get_ports sys_rst_n]

# PCIe Gen3 x4 lanes: assigned by the PCIe IP / I/O planner (GTH quads).
# (No manual PACKAGE_PIN needed for GTH pins; they are fixed by the IP.)

# HyperRAM interface (2x 24-ball 6x8 mm sites): TBD.
# DDR4 (v1.5 variant): TBD.

# Status LED.
# set_property PACKAGE_PIN <PIN> [get_ports status_led]
# set_property IOSTANDARD  LVCMOS18 [get_ports status_led]
