// hyperram_ctrl.v
// ---------------------------------------------------------------------------
// HyperRAM (PSRAM) controller for the AU7P M.2 SNN accelerator.
//
// Targets: Infineon S80KS5122 (512 Mb) or ISSI equivalents, 8-bit DDR.
// Supports: single/burst read/write, configurable initial latency,
// RWDS-driven refresh extension, IDDR/ODDR for production DDR timing.
//
// HyperRAM protocol (simplified for skeleton):
//   1. CS# low, 3-cycle command/address (CA) phase on DQ[7:0] (DDR, 48 bits).
//      RWDS is sampled during CA: if high, a refresh is pending and the
//      host must add 4 (or 8) latency cycles.
//   2. Initial latency (device-dependent, 5-7 cycles) + refresh extension.
//      RWDS goes low during the last latency cycle to signal data ready.
//   3. Data phase: BURST_LEN words (16 bits each, DDR = 8 bits per edge).
//   4. CS# high ends the transaction.
//
// Clocking: single clock domain (sys_clk = HyperRAM CK).  In production,
// sys_clk is the HyperRAM CK (100-200 MHz DDR).  DQ and RWDS are captured/
// driven on both clock edges using IDDR/ODDR primitives (USE_IDDR_ODDR=1).
// When USE_IDDR_ODDR=0 (simulation), plain registers are used on the rising
// edge only (SDR approximation).
//
// Parameters:
//   INIT_LATENCY   - base initial latency in clock cycles (default 6)
//   BURST_LEN     - number of 16-bit words per transaction (default 4)
//   REFRESH_EXT   - extra latency cycles when refresh is pending (default 4)
//   USE_IDDR_ODDR - instantiate IDDR/ODDR primitives for production (default 0)
//
// Ports:
//   sys_clk      - system clock (= HyperRAM CK)
//   rst_n        - active-low reset
//   HyperRAM pins: cs_n, ck, ck_n, dq[7:0] (inout), rwds (inout), reset_n
//   User interface: req, we, addr[23:0], wdata[15:0], wdata_valid,
//                   rdata[15:0], rvalid, busy, done, burst_cnt
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

module hyperram_ctrl #(
    parameter INIT_LATENCY   = 6,
    parameter BURST_LEN     = 4,
    parameter REFRESH_EXT   = 4,
    parameter USE_IDDR_ODDR = 0
) (
    input  wire        sys_clk,
    input  wire        rst_n,

    output reg         hr_cs_n,
    output reg         hr_ck,
    output reg         hr_ck_n,
    output reg         hr_reset_n,
    inout  wire [7:0]  hr_dq,
    inout  wire        hr_rwds,

    input  wire        req,
    input  wire        we,
    input  wire [23:0] addr,
    input  wire [15:0] wdata,
    input  wire        wdata_valid,
    output reg  [15:0] rdata,
    output reg         rvalid,
    output reg         busy,
    output reg         done,
    output reg  [3:0]  burst_cnt
);

    // -----------------------------------------------------------------------
    // State machine.
    // -----------------------------------------------------------------------
    localparam ST_IDLE = 3'd0;
    localparam ST_CA   = 3'd1;
    localparam ST_LAT  = 3'd2;
    localparam ST_DATA = 3'd3;
    localparam ST_DONE = 3'd4;

    reg [2:0]  state;
    reg [1:0]  ca_cnt;
    reg [4:0]  lat_cnt;
    reg [3:0]  data_cnt;
    reg        we_reg;
    reg [23:0] addr_reg;
    reg [15:0] wdata_reg;
    reg        refresh_pending;
    reg        rwds_ca_sample;

    // DQ output enable and output data.
    reg        dq_oe;
    reg [7:0]  dq_out_rise;   // data driven on rising edge
    reg [7:0]  dq_out_fall;   // data driven on falling edge (DDR)
    reg        rwds_oe;
    reg        rwds_out_rise;
    reg        rwds_out_fall;

    // Read data capture (rising + falling edge).
    reg [7:0]  rdata_rise;
    reg [7:0]  rdata_fall;

    // IDDR/ODDR wires (production only).
    wire [7:0] iddr_q1;   // rising-edge capture
    wire [7:0] iddr_q2;   // falling-edge capture
    wire [7:0] oddr_dq;   // ODDR output

    // Simulation: direct register capture (SDR approximation).
    // Production: IDDR captures on both edges.
    generate
        if (USE_IDDR_ODDR) begin : gen_prod
            // IDDR: capture DQ on both edges (one instance per bit).
            genvar i;
            for (i = 0; i < 8; i = i + 1) begin : iddr_gen
                IDDR #(
                    .DDR_CLK_EDGE ("SAME_EDGE_PIPELINED"),
                    .INIT_Q1      (1'b0),
                    .INIT_Q2      (1'b0),
                    .SRTYPE       ("SYNC")
                ) u_iddr (
                    .Q1 (iddr_q1[i]),
                    .Q2 (iddr_q2[i]),
                    .C  (sys_clk),
                    .CE (1'b1),
                    .D  (hr_dq[i]),
                    .R  (1'b0),
                    .S  (1'b0)
                );
            end
            // ODDR: drive DQ on both edges.
            for (i = 0; i < 8; i = i + 1) begin : oddr_gen
                ODDR #(
                    .DDR_CLK_EDGE ("SAME_EDGE"),
                    .INIT         (1'b0),
                    .SRTYPE       ("SYNC")
                ) u_oddr (
                    .Q  (oddr_dq[i]),
                    .C  (sys_clk),
                    .CE (1'b1),
                    .D1 (dq_out_rise[i]),
                    .D2 (dq_out_fall[i]),
                    .R  (1'b0),
                    .S  (1'b0)
                );
            end
            assign hr_dq = dq_oe ? oddr_dq : 8'bz;
        end else begin : gen_sim
            assign hr_dq = dq_oe ? dq_out_rise : 8'bz;
            // Simulation: capture on rising edge only.
            always @(posedge sys_clk) begin
                if (!rst_n) begin
                    rdata_rise <= 8'b0;
                    rdata_fall <= 8'b0;
                end else begin
                    rdata_rise <= hr_dq;
                    rdata_fall <= hr_dq;  // same in sim (no DDR)
                end
            end
        end
    endgenerate

    assign hr_rwds = rwds_oe ? rwds_out_rise : 1'bz;

    // Clock generation.
    always @(posedge sys_clk or negedge rst_n) begin
        if (!rst_n) begin
            hr_ck   <= 1'b0;
            hr_ck_n <= 1'b1;
        end else begin
            hr_ck   <= 1'b1;
            hr_ck_n <= 1'b0;
        end
    end

    // -----------------------------------------------------------------------
    // Main FSM.
    // -----------------------------------------------------------------------
    always @(posedge sys_clk or negedge rst_n) begin
        if (!rst_n) begin
            state           <= ST_IDLE;
            hr_cs_n         <= 1'b1;
            hr_reset_n      <= 1'b1;
            ca_cnt          <= 2'd0;
            lat_cnt         <= 5'd0;
            data_cnt        <= 4'd0;
            we_reg          <= 1'b0;
            addr_reg        <= 24'd0;
            wdata_reg       <= 16'd0;
            refresh_pending <= 1'b0;
            rwds_ca_sample  <= 1'b0;
            dq_oe           <= 1'b0;
            dq_out_rise     <= 8'd0;
            dq_out_fall     <= 8'd0;
            rwds_oe         <= 1'b0;
            rwds_out_rise   <= 1'b0;
            rwds_out_fall   <= 1'b0;
            rdata           <= 16'd0;
            rvalid          <= 1'b0;
            busy            <= 1'b0;
            done            <= 1'b0;
            burst_cnt       <= 4'd0;
        end else begin
            rvalid    <= 1'b0;
            done      <= 1'b0;

            case (state)
                ST_IDLE: begin
                    hr_cs_n    <= 1'b1;
                    dq_oe      <= 1'b0;
                    rwds_oe    <= 1'b0;
                    busy       <= 1'b0;
                    burst_cnt  <= 4'd0;
                    if (req) begin
                        we_reg    <= we;
                        addr_reg  <= addr;
                        wdata_reg <= wdata;
                        busy      <= 1'b1;
                        hr_cs_n   <= 1'b0;
                        hr_reset_n<= 1'b1;
                        ca_cnt    <= 2'd0;
                        refresh_pending <= 1'b0;
                        state     <= ST_CA;
                    end
                end

                ST_CA: begin
                    hr_cs_n <= 1'b0;
                    dq_oe   <= 1'b1;
                    rwds_oe <= 1'b0;
                    if (ca_cnt == 2'd0) begin
                        rwds_ca_sample <= (hr_rwds === 1'b1);
                    end
                    case (ca_cnt)
                        2'd0: begin
                            dq_out_rise <= {we_reg, 1'b0, 1'b1, addr_reg[22:16]};
                            dq_out_fall <= addr_reg[15:8];  // falling edge = next byte
                            ca_cnt <= 2'd1;
                        end
                        2'd1: begin
                            dq_out_rise <= addr_reg[15:8];
                            dq_out_fall <= addr_reg[7:0];
                            ca_cnt <= 2'd2;
                        end
                        2'd2: begin
                            dq_out_rise <= addr_reg[7:0];
                            dq_out_fall <= 8'b0;
                            ca_cnt <= 2'd0;
                            refresh_pending <= rwds_ca_sample;
                            lat_cnt <= (rwds_ca_sample) ?
                                (INIT_LATENCY + REFRESH_EXT - 1) :
                                (INIT_LATENCY - 1);
                            state   <= ST_LAT;
                        end
                    endcase
                end

                ST_LAT: begin
                    hr_cs_n <= 1'b0;
                    dq_oe   <= 1'b0;
                    rwds_oe <= 1'b0;
                    if (lat_cnt == 0) begin
                        data_cnt  <= 4'd0;
                        burst_cnt <= 4'd0;
                        state     <= ST_DATA;
                    end else begin
                        lat_cnt <= lat_cnt - 1;
                    end
                end

                ST_DATA: begin
                    hr_cs_n <= 1'b0;
                    if (we_reg) begin
                        dq_oe       <= 1'b1;
                        rwds_oe     <= 1'b1;
                        // DDR: high byte on rising edge, low byte on falling edge.
                        dq_out_rise <= wdata_reg[15:8];
                        dq_out_fall <= wdata_reg[7:0];
                        rwds_out_rise <= 1'b1;
                        rwds_out_fall <= 1'b1;
                        data_cnt   <= data_cnt + 1;
                        burst_cnt  <= data_cnt;
                        if (data_cnt == BURST_LEN - 1) begin
                            state <= ST_DONE;
                        end
                    end else begin
                        dq_oe   <= 1'b0;
                        rwds_oe <= 1'b0;
                        // DDR capture: combine rising + falling edge.
                        if (USE_IDDR_ODDR) begin
                            rdata  <= {iddr_q1, iddr_q2};
                        end else begin
                            rdata  <= {rdata_rise, rdata_fall};
                        end
                        rvalid <= 1'b1;
                        data_cnt  <= data_cnt + 1;
                        burst_cnt <= data_cnt;
                        if (data_cnt == BURST_LEN - 1) begin
                            state <= ST_DONE;
                        end
                    end
                end

                ST_DONE: begin
                    hr_cs_n <= 1'b1;
                    dq_oe   <= 1'b0;
                    rwds_oe <= 1'b0;
                    busy    <= 1'b0;
                    done    <= 1'b1;
                    state   <= ST_IDLE;
                end

                default: state <= ST_IDLE;
            endcase
        end
    end

endmodule
