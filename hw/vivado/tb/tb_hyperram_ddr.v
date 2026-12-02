// tb_hyperram_ddr.v
// Synthesis wrapper: instantiates hyperram_ctrl with USE_IDDR_ODDR=1 so
// synth_design elaborates the IDDR/ODDR/clock-forwarding primitives for AU7P.
`timescale 1ns / 1ps

module tb_hyperram_ddr (
    input  wire        sys_clk,
    input  wire        sys_clk_90,
    input  wire        sys_clk_180,
    input  wire        rst_n,
    output wire        hr_cs_n,
    output wire        hr_ck,
    output wire        hr_ck_n,
    output wire        hr_reset_n,
    inout  wire [7:0]  hr_dq,
    inout  wire        hr_rwds,
    input  wire        req,
    input  wire        we,
    input  wire [23:0] addr,
    input  wire [15:0] wdata,
    input  wire        wdata_valid,
    output wire [15:0] rdata,
    output wire        rvalid,
    output wire        busy,
    output wire        done,
    output wire        error,
    output wire [3:0]  burst_cnt
);

    hyperram_ctrl #(
        .INIT_LATENCY   (7),
        .BURST_LEN     (4),
        .USE_IDDR_ODDR (1)
    ) u_ctrl (
        .sys_clk       (sys_clk),
        .sys_clk_90    (sys_clk_90),
        .sys_clk_180   (sys_clk_180),
        .rst_n         (rst_n),
        .hr_cs_n       (hr_cs_n),
        .hr_ck         (hr_ck),
        .hr_ck_n       (hr_ck_n),
        .hr_reset_n    (hr_reset_n),
        .hr_dq         (hr_dq),
        .hr_rwds       (hr_rwds),
        .req           (req),
        .we            (we),
        .addr          (addr),
        .wdata         (wdata),
        .wdata_valid   (wdata_valid),
        .rdata         (rdata),
        .rvalid        (rvalid),
        .busy          (busy),
        .done          (done),
        .error         (error),
        .burst_cnt     (burst_cnt)
    );

endmodule
