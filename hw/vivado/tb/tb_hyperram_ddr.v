// tb_hyperram_ddr.v
// Test wrapper: instantiates hyperram_ctrl with USE_IDDR_ODDR=1 to verify
// that the IDDR/ODDR primitives synthesize for AU7P.
`timescale 1ns / 1ps

module tb_hyperram_ddr (
    input  wire        sys_clk,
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
    output wire [3:0]  burst_cnt
);

    hyperram_ctrl #(
        .INIT_LATENCY   (6),
        .BURST_LEN     (4),
        .REFRESH_EXT   (4),
        .USE_IDDR_ODDR (1)
    ) u_ctrl (
        .sys_clk       (sys_clk),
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
        .burst_cnt     (burst_cnt)
    );

endmodule
