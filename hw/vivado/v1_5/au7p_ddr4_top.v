// au7p_ddr4_top.v
// ---------------------------------------------------------------------------
// Top-level for the AU7P (XCAU7P-SBVC484-2-I) v1.5 board (PCIe + x16 DDR4).
//
// Target board: M.2 2280, pcie_snn_v1_5 (AU7P + 1x x16 DDR4).
// PCIe IP: pcie4c_uscale_plus (Gen3, x4, endpoint, BAR0 256 KB, MSI 4 vectors).
// DDR4: MIG (ddr4 IP, x16, 2400 MT/s, Micron MT40A256M16GE-083E as
//       closest supported equivalent to ISSI IS43QR16256B-083RBL).
//
// Status: SKELETON.  AXI4-Stream and DDR4 user interfaces are tied off.
// See hw/vivado/v1_5/README.md.
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

module au7p_ddr4_top (
    // 100 MHz PCIe reference clock (differential).
    input  wire        sys_clk_p,
    input  wire        sys_clk_n,

    // PERST# (active low).
    input  wire        perst_n,

    // PCIe Gen3 x4 lanes.
    input  wire [3:0]  pci_exp_rxp,
    input  wire [3:0]  pci_exp_rxn,
    output wire [3:0]  pci_exp_txp,
    output wire [3:0]  pci_exp_txn,

    // DDR4 interface (x16).
    output wire [16:0] c0_ddr4_adr,
    output wire [1:0]  c0_ddr4_ba,
    output wire [0:0]  c0_ddr4_bg,
    output wire        c0_ddr4_reset_n,
    output wire        c0_ddr4_act_n,
    output wire [0:0]  c0_ddr4_ck_t,
    output wire [0:0]  c0_ddr4_ck_c,
    output wire [0:0]  c0_ddr4_cke,
    output wire [0:0]  c0_ddr4_cs_n,
    output wire [0:0]  c0_ddr4_odt,
    inout  wire [15:0] c0_ddr4_dq,
    inout  wire [1:0]  c0_ddr4_dqs_t,
    inout  wire [1:0]  c0_ddr4_dqs_c,
    inout  wire [1:0]  c0_ddr4_dm_dbi_n,

    // User-visible status.
    output wire        status_led
);

    // Single-ended 100 MHz reference clock.
    wire sys_clk;
    IBUFDS #(.DIFF_TERM("FALSE"), .IOSTANDARD("DEFAULT")) u_ibufds_refclk (
        .I(sys_clk_p), .IB(sys_clk_n), .O(sys_clk)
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

    // DDR4 MIG (x16, 2400 MT/s).  App interface tied off for skeleton.
    // The MIG provides c0_ddr4_ui_clk (user clock) and c0_ddr4_ui_clk_sync_rst.
    ddr4_0 u_ddr4 (
        .sys_rst                  (1'b0),
        .c0_sys_clk_p             (sys_clk),
        .c0_sys_clk_n             (1'b0),
        .c0_ddr4_act_n            (c0_ddr4_act_n),
        .c0_ddr4_adr              (c0_ddr4_adr),
        .c0_ddr4_ba               (c0_ddr4_ba),
        .c0_ddr4_bg               (c0_ddr4_bg),
        .c0_ddr4_cke              (c0_ddr4_cke),
        .c0_ddr4_odt              (c0_ddr4_odt),
        .c0_ddr4_cs_n             (c0_ddr4_cs_n),
        .c0_ddr4_ck_t             (c0_ddr4_ck_t),
        .c0_ddr4_ck_c             (c0_ddr4_ck_c),
        .c0_ddr4_reset_n          (c0_ddr4_reset_n),
        .c0_ddr4_dm_dbi_n         (c0_ddr4_dm_dbi_n),
        .c0_ddr4_dq               (c0_ddr4_dq),
        .c0_ddr4_dqs_c            (c0_ddr4_dqs_c),
        .c0_ddr4_dqs_t            (c0_ddr4_dqs_t),
        .c0_init_calib_complete   (),
        .c0_ddr4_ui_clk           (),
        .c0_ddr4_ui_clk_sync_rst (),
        .dbg_clk                  (),
        .c0_ddr4_app_addr         (28'b0),
        .c0_ddr4_app_cmd          (3'b0),
        .c0_ddr4_app_en           (1'b0),
        .c0_ddr4_app_hi_pri       (1'b0),
        .c0_ddr4_app_wdf_data     (128'b0),
        .c0_ddr4_app_wdf_end      (1'b0),
        .c0_ddr4_app_wdf_mask     (16'b0),
        .c0_ddr4_app_wdf_wren     (1'b0),
        .c0_ddr4_app_rd_data      (),
        .c0_ddr4_app_rd_data_end  (),
        .c0_ddr4_app_rd_data_valid(),
        .c0_ddr4_app_rdy          (),
        .c0_ddr4_app_wdf_rdy      (),
        .dbg_bus                  ()
    );

endmodule
