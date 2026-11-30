// au7p_pcie_top.v
// ---------------------------------------------------------------------------
// Top-level for the AU7P (XCAU7P-SBVC484-2-I) PCIe Gen3 x4 endpoint board.
//
// Target board: M.2 2280, pcie_snn_v1 (AU7P + 2x HyperRAM).
// PCIe IP: pcie4c_uscale_plus (Gen3, x4, endpoint, BAR0 256 KB, MSI 4 vectors).
// HyperRAM: two 512 Mb sites (hr0, hr1) — ports defined for I/O planning.
//
// Status: SKELETON.  AXI4-Stream user interfaces are tied to 0 (no traffic).
// HyperRAM ports are top-level placeholders for I/O planning; the controller
// (hyperram_ctrl.v) is not yet instantiated.  See hw/vivado/README.md.
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

module au7p_pcie_top (
    // 100 MHz PCIe reference clock from the M.2 edge connector (differential).
    input  wire        sys_clk_p,
    input  wire        sys_clk_n,

    // PERST# from the M.2 edge connector (active low).
    input  wire        perst_n,

    // PCIe Gen3 x4 lanes.
    input  wire [3:0]  pci_exp_rxp,
    input  wire [3:0]  pci_exp_rxn,
    output wire [3:0]  pci_exp_txp,
    output wire [3:0]  pci_exp_txn,

    // HyperRAM 0 interface.
    output wire        hr0_cs_n,
    output wire        hr0_ck,
    output wire        hr0_ck_n,
    inout  wire [7:0]  hr0_dq,
    inout  wire        hr0_rwds,
    output wire        hr0_reset_n,

    // HyperRAM 1 interface.
    output wire        hr1_cs_n,
    output wire        hr1_ck,
    output wire        hr1_ck_n,
    inout  wire [7:0]  hr1_dq,
    inout  wire        hr1_rwds,
    output wire        hr1_reset_n,

    // User-visible status.
    output wire        status_led
);

    // Single-ended 100 MHz reference clock.
    wire sys_clk_raw;
    IBUFDS #(
        .DIFF_TERM  ("FALSE"),
        .IOSTANDARD ("DEFAULT")
    ) u_ibufds_refclk (
        .I  (sys_clk_p),
        .IB (sys_clk_n),
        .O  (sys_clk_raw)
    );

    // Global clock buffer.
    wire sys_clk;
    BUFG u_bufg_refclk (
        .I (sys_clk_raw),
        .O (sys_clk)
    );

    // PCIe hard block (Gen3 x4 endpoint).
    pcie4c_0 u_pcie4c (
        .sys_clk            (sys_clk),
        .sys_clk_gt         (1'b0),
        .sys_reset          (perst_n),

        .pci_exp_rxp        (pci_exp_rxp),
        .pci_exp_rxn        (pci_exp_rxn),
        .pci_exp_txp        (pci_exp_txp),
        .pci_exp_txn        (pci_exp_txn),

        .user_lnk_up        (status_led),

        .s_axis_rq_tdata    (128'b0),
        .s_axis_rq_tkeep    (4'b0),
        .s_axis_rq_tlast    (1'b0),
        .s_axis_rq_tuser    (62'b0),
        .s_axis_rq_tvalid   (1'b0),

        .m_axis_rc_tready   (1'b1),
        .m_axis_cq_tready   (1'b1),

        .s_axis_cc_tdata    (128'b0),
        .s_axis_cc_tkeep    (4'b0),
        .s_axis_cc_tlast    (1'b0),
        .s_axis_cc_tuser    (33'b0),
        .s_axis_cc_tvalid   (1'b0),

        .pcie_cq_np_req     (2'b0),

        .cfg_mgmt_addr          (10'b0),
        .cfg_mgmt_function_number (8'b0),
        .cfg_mgmt_write         (1'b0),
        .cfg_mgmt_write_data    (32'b0),
        .cfg_mgmt_byte_enable   (4'b0),
        .cfg_mgmt_read          (1'b0),
        .cfg_mgmt_debug_access  (1'b0),

        .cfg_dsn                (64'b0),
        .cfg_fc_sel             (3'b0),
        .cfg_msg_transmit       (1'b0),
        .cfg_msg_transmit_type  (3'b0),
        .cfg_msg_transmit_data  (32'b0),

        .cfg_err_cor_in         (1'b0),
        .cfg_err_uncor_in       (1'b0),
        .cfg_flr_done           (4'b0),
        .cfg_interrupt_int      (4'b0),
        .cfg_interrupt_pending  (4'b0),
        .cfg_interrupt_msi_attr (3'b0),
        .cfg_interrupt_msi_int  (32'b0),
        .cfg_interrupt_msi_pending_status (32'b0),
        .cfg_interrupt_msi_pending_status_function_num (2'b0),
        .cfg_interrupt_msi_select (2'b0),
        .cfg_interrupt_msi_tph_type (2'b0),
        .cfg_vf_flr_done        (1'b0),
        .cfg_vf_flr_func_num    (8'b0),

        .cfg_config_space_enable (1'b0),
        .cfg_ds_bus_number       (8'b0),
        .cfg_ds_device_number    (5'b0),
        .cfg_ds_port_number      (8'b0),
        .cfg_interrupt_msi_function_number (8'b0),
        .cfg_interrupt_msi_tph_st_tag (8'b0),

        .cfg_hot_reset_in (1'b0),
        .cfg_interrupt_msi_pending_status_data_enable (1'b0),
        .cfg_interrupt_msi_tph_present (1'b0),
        .cfg_link_training_enable (1'b0),
        .cfg_pm_aspm_l1_entry_reject (1'b0),
        .cfg_pm_aspm_tx_l0s_entry_disable (1'b0),
        .cfg_power_state_change_ack (1'b0),
        .cfg_req_pm_transition_l23_ready (1'b0)
    );

    // HyperRAM ports are top-level placeholders for I/O planning.
    // They are tied off (no controller instantiated yet).
    assign hr0_cs_n    = 1'b1;
    assign hr0_ck      = 1'b0;
    assign hr0_ck_n    = 1'b1;
    assign hr0_dq      = 8'bz;
    assign hr0_rwds    = 1'bz;
    assign hr0_reset_n = 1'b1;

    assign hr1_cs_n    = 1'b1;
    assign hr1_ck      = 1'b0;
    assign hr1_ck_n    = 1'b1;
    assign hr1_dq      = 8'bz;
    assign hr1_rwds    = 1'bz;
    assign hr1_reset_n = 1'b1;

endmodule
