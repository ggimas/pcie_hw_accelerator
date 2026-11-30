// au7p_pcie_top.v
// ---------------------------------------------------------------------------
// Top-level for the AU7P (XCAU7P-SBVC484-2-I) PCIe Gen3 x4 endpoint board.
//
// Target board: M.2 2280, pcie_snn_v1 (AU7P + 2x HyperRAM).
//
// Status: SKELETON.  PCIe IP, clocking, reset and I/O are not yet wired.
// See hw/vivado/README.md for the next steps and hw/project/v1_au7p for the
// board floorplan.
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

module au7p_pcie_top (
    // 100 MHz PCIe reference clock from the M.2 edge connector.
    input  wire        sys_clk_p,
    input  wire        sys_clk_n,

    // PERST# from the M.2 edge connector (active low).
    input  wire        sys_rst_n,

    // PCIe Gen3 x4 lanes (GTH transceivers; pins assigned in XDC).
    // These are placeholders for the lane differential pairs; the PCIe IP
    // owns the actual transceiver pins.
    // (Lane wiring is done inside the pcie4_uscale_plus IP instance.)

    // User-visible status (optional, for bring-up).
    output wire        status_led
);

    // Tie-off so the module is not empty; remove once the PCIe IP is in.
    assign status_led = sys_rst_n;

    // TODO: instantiate pcie4_uscale_plus (Gen3 x4, endpoint) here.
    // TODO: add clocking wizard for the 100/250 MHz user clocks.
    // TODO: connect HyperRAM controller to the PCIe BAR / user logic.

endmodule
