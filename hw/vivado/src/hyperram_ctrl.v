// hyperram_ctrl.v
// ---------------------------------------------------------------------------
// HyperRAM (PSRAM) controller skeleton for the AU7P M.2 SNN accelerator.
//
// Targets: Infineon S80KS5122 (512 Mb) or ISSI equivalents, 8-bit DDR.
// Interface: single 16-bit read / single 16-bit write per transaction, with
// a configurable initial latency.  Burst mode is left as a TODO.
//
// HyperRAM protocol (simplified):
//   1. CS# low, 3-cycle command/address (CA) phase on DQ[7:0] (DDR, 48 bits).
//   2. RWDS indicates refresh need during CA; host adds latency if asserted.
//   3. Initial latency (device-dependent, 5-7 cycles) before data phase.
//   4. Data phase: 16 bits per clock (8 bits on each edge of CK).
//   5. CS# high ends the transaction.
//
// Clocking: single clock domain (sys_clk).  In production, sys_clk must be
// the HyperRAM CK (typically 100-200 MHz DDR) and DQ/RWDS must be captured
// with IDDR/ODDR primitives.  This skeleton uses plain registers for clarity.
//
// Parameters:
//   INIT_LATENCY  - initial latency in clock cycles (default 6)
//
// Ports:
//   sys_clk      - system clock (= HyperRAM CK in this skeleton)
//   rst_n        - active-low reset
//   HyperRAM pins: cs_n, ck, ck_n, dq[7:0] (inout), rwds (inout), reset_n
//   User interface: req, we, addr[23:0], wdata[15:0], rdata[15:0],
//                   rvalid, busy, done
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

module hyperram_ctrl #(
    parameter INIT_LATENCY = 6
) (
    // System clock and reset.
    input  wire        sys_clk,
    input  wire        rst_n,

    // HyperRAM physical interface.
    output reg         hr_cs_n,       // chip select (active low)
    output reg         hr_ck,         // clock
    output reg         hr_ck_n,       // clock (inverted)
    output reg         hr_reset_n,    // device reset (active low)
    inout  wire [7:0]  hr_dq,        // data (bidirectional)
    inout  wire        hr_rwds,      // read/write data strobe (bidirectional)

    // User interface.
    input  wire        req,           // request (pulse, 1 cycle)
    input  wire        we,            // 1 = write, 0 = read
    input  wire [23:0] addr,          // byte address (word-aligned internally)
    input  wire [15:0] wdata,         // write data
    output reg  [15:0] rdata,         // read data
    output reg         rvalid,        // read data valid (1 cycle)
    output reg         busy,          // controller busy
    output reg         done            // transaction complete (1 cycle pulse)
);

    // -----------------------------------------------------------------------
    // State machine.
    // -----------------------------------------------------------------------
    localparam ST_IDLE   = 3'd0;
    localparam ST_CA     = 3'd1;   // command/address phase (3 cycles)
    localparam ST_LAT    = 3'd2;   // initial latency
    localparam ST_DATA   = 3'd3;   // data phase (1 word)
    localparam ST_DONE   = 3'd4;   // completion pulse

    reg [2:0]  state;
    reg [1:0]  ca_cnt;            // CA cycle counter (0-2)
    reg [3:0]  lat_cnt;           // latency counter
    reg        we_reg;            // latched write enable
    reg [23:0] addr_reg;          // latched address
    reg [15:0] wdata_reg;         // latched write data

    // DQ output enable and output data.
    reg        dq_oe;             // 1 = driving DQ
    reg [7:0]  dq_out;
    reg        rwds_oe;           // 1 = driving RWDS (write)
    reg        rwds_out;

    assign hr_dq   = dq_oe   ? dq_out   : 8'bz;
    assign hr_rwds = rwds_oe ? rwds_out : 1'bz;

    // Clock generation: CK = sys_clk, CK# = ~sys_clk (simple, no phase control).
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
            state     <= ST_IDLE;
            hr_cs_n   <= 1'b1;
            hr_reset_n<= 1'b1;
            ca_cnt    <= 2'd0;
            lat_cnt   <= 4'd0;
            we_reg    <= 1'b0;
            addr_reg  <= 24'd0;
            wdata_reg <= 16'd0;
            dq_oe     <= 1'b0;
            dq_out    <= 8'd0;
            rwds_oe   <= 1'b0;
            rwds_out  <= 1'b0;
            rdata     <= 16'd0;
            rvalid    <= 1'b0;
            busy      <= 1'b0;
            done      <= 1'b0;
        end else begin
            // Default pulse signals.
            rvalid <= 1'b0;
            done   <= 1'b0;

            case (state)
                ST_IDLE: begin
                    hr_cs_n    <= 1'b1;
                    dq_oe      <= 1'b0;
                    rwds_oe    <= 1'b0;
                    busy       <= 1'b0;
                    if (req) begin
                        we_reg    <= we;
                        addr_reg  <= addr;
                        wdata_reg <= wdata;
                        busy      <= 1'b1;
                        hr_cs_n   <= 1'b0;
                        hr_reset_n<= 1'b1;
                        ca_cnt    <= 2'd0;
                        state     <= ST_CA;
                    end
                end

                ST_CA: begin
                    // 3-cycle command/address phase.  Each cycle sends 16 bits
                    // over the 8-bit DDR bus.  Here we send a simplified
                    // address pattern: {RW, addr[22:16], addr[15:8], addr[7:0]}
                    // over 3 cycles.  A real implementation must follow the
                    // S80KS5122 CA format (R/W#, Register/Memory#, burst type,
                    // row/column address, refresh).
                    hr_cs_n <= 1'b0;
                    dq_oe   <= 1'b1;
                    case (ca_cnt)
                        2'd0: begin
                            // Cycle 0: {R/W#, Register/Memory#, burst, addr[22:16]}
                            dq_out <= {we_reg, 1'b0, 1'b1, addr_reg[22:16]};
                            ca_cnt <= 2'd1;
                        end
                        2'd1: begin
                            // Cycle 1: addr[15:8]
                            dq_out <= addr_reg[15:8];
                            ca_cnt <= 2'd2;
                        end
                        2'd2: begin
                            // Cycle 2: addr[7:0]
                            dq_out <= addr_reg[7:0];
                            ca_cnt <= 2'd0;
                            lat_cnt <= 4'd0;
                            state   <= ST_LAT;
                        end
                    endcase
                    // RWDS direction: device-driven during CA.  Host releases.
                    rwds_oe <= 1'b0;
                end

                ST_LAT: begin
                    // Initial latency: wait INIT_LATENCY cycles.
                    // In a real design, RWDS indicates whether a refresh is
                    // needed (extend latency by 2 cycles if asserted).
                    hr_cs_n <= 1'b0;
                    dq_oe   <= 1'b0;
                    rwds_oe <= 1'b0;
                    if (lat_cnt == INIT_LATENCY - 1) begin
                        lat_cnt <= 4'd0;
                        state   <= ST_DATA;
                    end else begin
                        lat_cnt <= lat_cnt + 1;
                    end
                end

                ST_DATA: begin
                    hr_cs_n <= 1'b0;
                    if (we_reg) begin
                        // Write: drive DQ with write data, RWDS high.
                        dq_oe   <= 1'b1;
                        rwds_oe <= 1'b1;
                        dq_out  <= wdata_reg[15:8];  // high byte first
                        rwds_out<= 1'b1;
                        // In a real DDR design, the low byte goes on the
                        // falling edge.  This skeleton sends only the high
                        // byte; extend for full 16-bit DDR.
                        state   <= ST_DONE;
                    end else begin
                        // Read: capture DQ, RWDS indicates data valid.
                        dq_oe   <= 1'b0;
                        rwds_oe <= 1'b0;
                        if (hr_rwds) begin
                            rdata  <= {hr_dq, 8'b0};  // high byte; extend for DDR
                            rvalid <= 1'b1;
                        end
                        state  <= ST_DONE;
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
