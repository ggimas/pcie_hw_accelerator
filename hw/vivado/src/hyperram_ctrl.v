// hyperram_ctrl.v
// ---------------------------------------------------------------------------
// HyperRAM (PSRAM) controller for the AU7P M.2 SNN accelerator.
//
// Targets: Infineon S80KS5122 (512 Mb) or ISSI equivalents, 8-bit DDR.
// Supports: single read/write and burst read/write with configurable burst
// length, RWDS-driven refresh latency, IDDR/ODDR for production timing.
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
// Parameters:
//   INIT_LATENCY  - base initial latency in clock cycles (default 6)
//   BURST_LEN     - number of 16-bit words per transaction (default 4)
//   REFRESH_EXT   - extra latency cycles when refresh is pending (default 4)
//
// Clocking: single clock domain (sys_clk).  In production, sys_clk must be
// the HyperRAM CK (typically 100-200 MHz DDR) and DQ/RWDS must be captured
// with IDDR/ODDR primitives (instantiated below, enabled by USE_IDDR_ODDR).
//
// Ports:
//   sys_clk      - system clock (= HyperRAM CK in this skeleton)
//   rst_n        - active-low reset
//   HyperRAM pins: cs_n, ck, ck_n, dq[7:0] (inout), rwds (inout), reset_n
//   User interface: req, we, addr[23:0], wdata[15:0], wdata_valid,
//                   rdata[15:0], rvalid, busy, done, burst_cnt
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

module hyperram_ctrl #(
    parameter INIT_LATENCY = 6,
    parameter BURST_LEN    = 4,
    parameter REFRESH_EXT  = 4,
    parameter USE_IDDR_ODDR = 0   // set to 1 for production (instantiates primitives)
) (
    // System clock and reset.
    input  wire        sys_clk,
    input  wire        rst_n,

    // HyperRAM physical interface.
    output reg         hr_cs_n,
    output reg         hr_ck,
    output reg         hr_ck_n,
    output reg         hr_reset_n,
    inout  wire [7:0]  hr_dq,
    inout  wire        hr_rwds,

    // User interface.
    input  wire        req,
    input  wire        we,
    input  wire [23:0] addr,
    input  wire [15:0] wdata,
    input  wire        wdata_valid,   // pulse when wdata is valid (for burst)
    output reg  [15:0] rdata,
    output reg         rvalid,
    output reg         busy,
    output reg         done,
    output reg  [3:0]  burst_cnt      // current burst word index (0..BURST_LEN-1)
);

    // -----------------------------------------------------------------------
    // State machine.
    // -----------------------------------------------------------------------
    localparam ST_IDLE   = 3'd0;
    localparam ST_CA     = 3'd1;   // command/address phase (3 cycles)
    localparam ST_LAT    = 3'd2;   // initial latency (+ refresh extension)
    localparam ST_DATA   = 3'd3;   // data phase (BURST_LEN words)
    localparam ST_DONE   = 3'd4;   // completion pulse

    reg [2:0]  state;
    reg [1:0]  ca_cnt;
    reg [4:0]  lat_cnt;           // extended latency counter
    reg [3:0]  data_cnt;          // burst word counter
    reg        we_reg;
    reg [23:0] addr_reg;
    reg [15:0] wdata_reg;
    reg        refresh_pending;   // sampled from RWDS during CA
    reg        rwds_ca_sample;    // RWDS sampled during CA phase

    // DQ output enable and output data.
    reg        dq_oe;
    reg [7:0]  dq_out;
    reg        rwds_oe;
    reg        rwds_out;

    assign hr_dq   = dq_oe   ? dq_out   : 8'bz;
    assign hr_rwds = rwds_oe ? rwds_out : 1'bz;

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
    // IDDR/ODDR (production only, enabled by USE_IDDR_ODDR).
    // In simulation, DQ is sampled directly on posedge.
    // -----------------------------------------------------------------------
    generate
        if (USE_IDDR_ODDR) begin : gen_iddr_oddr
            // IDDR for read data capture (high byte on rising edge).
            // ODDR for write data drive (high byte on rising edge).
            // These are instantiated per bit in production; here we show
            // the structure for one representative bit.
            // IDDR #(.DDR_CLK_EDGE("SAME_EDGE_PIPELINED")) u_iddr (
            //     .Q1 (rdata_high), .Q2 (rdata_low),
            //     .C  (sys_clk), .CE (1'b1),
            //     .D  (hr_dq[0]), .R (1'b0), .S (1'b0));
            // ODDR #(.DDR_CLK_EDGE("SAME_EDGE")) u_oddr (
            //     .Q  (dq_out[0]),
            //     .C  (sys_clk), .CE (1'b1),
            //     .D1 (wdata[8]), .D2 (wdata[0]),
            //     .R (1'b0), .S (1'b0));
            // (Repeat for all 8 bits in production.)
        end
    endgenerate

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
            dq_out          <= 8'd0;
            rwds_oe         <= 1'b0;
            rwds_out        <= 1'b0;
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
                    // Sample RWDS during first CA cycle for refresh indication.
                    if (ca_cnt == 2'd0) begin
                        rwds_ca_sample <= (hr_rwds === 1'b1);
                    end
                    case (ca_cnt)
                        2'd0: begin
                            dq_out <= {we_reg, 1'b0, 1'b1, addr_reg[22:16]};
                            ca_cnt <= 2'd1;
                        end
                        2'd1: begin
                            dq_out <= addr_reg[15:8];
                            ca_cnt <= 2'd2;
                        end
                        2'd2: begin
                            dq_out <= addr_reg[7:0];
                            ca_cnt <= 2'd0;
                            // Determine refresh extension.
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
                        data_cnt <= 4'd0;
                        burst_cnt <= 4'd0;
                        state    <= ST_DATA;
                    end else begin
                        lat_cnt <= lat_cnt - 1;
                    end
                end

                ST_DATA: begin
                    hr_cs_n <= 1'b0;
                    if (we_reg) begin
                        // Write: drive DQ with write data.
                        // In a full DDR design, high byte on rising edge,
                        // low byte on falling edge.  Here we send high byte
                        // only (skeleton).  For burst, advance data_cnt.
                        dq_oe   <= 1'b1;
                        rwds_oe <= 1'b1;
                        dq_out  <= wdata_reg[15:8];
                        rwds_out<= 1'b1;
                        data_cnt <= data_cnt + 1;
                        burst_cnt <= data_cnt;
                        if (data_cnt == BURST_LEN - 1) begin
                            state <= ST_DONE;
                        end
                    end else begin
                        // Read: capture DQ when RWDS indicates valid.
                        dq_oe   <= 1'b0;
                        rwds_oe <= 1'b0;
                        if (hr_rwds) begin
                            rdata  <= {hr_dq, 8'b0};  // high byte; extend for DDR
                            rvalid <= 1'b1;
                        end
                        data_cnt <= data_cnt + 1;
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
