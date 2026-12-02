// hyperram_model.v
// ---------------------------------------------------------------------------
// Behavioural HyperRAM model for the controller testbenches.
//
// Models the parts of the S80KS5122 that the controller can get wrong: the
// 48-bit CA word decode (datasheet table 3), the RWDS latency indication, the
// initial latency, and the DDR data phase in both directions.
//
// The model is clocked by the CK that the controller forwards (sys_clk_90) and
// samples/drives DQ exactly on its edges.  It launches read data TCO_NS after
// the CK edge, which is what makes the host's 180-degree capture clock land in
// the middle of each byte.
//
// Timing, in CK half cycles counted from the first CK edge with CS# low:
//   h = 0..5         three CA words, two bytes each
//   latency          L = 2 x INIT_LATENCY clock cycles (this part's fixed
//                    latency mode always drives RWDS high during CA)
//   data             one word per clock cycle, byte A on the CK rising edge
//                    and byte B on the falling edge (datasheet section 4.2)
//
// The data phase is forced to start on a CK *rising* edge, as the datasheet
// requires ("the first byte of data in each word is presented on the rising
// edge of CK"), so the latency stretches by half a cycle when the CA phase
// began on a falling edge.
//
// RWDS: driven high during CA, then released.  The datasheet has the device
// drive it as a read strobe during reads; the controller ignores it, so the
// model leaves it high-Z instead of toggling it.
//
// Not synthesizable (delays, unbounded burst).  Testbench only.
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

module hyperram_model #(
    parameter INIT_LATENCY = 7,
    parameter ADDR_BITS    = 12,
    parameter TCO_NS       = 1.0
) (
    input  wire       clk90,
    input  wire       cs_n,
    inout  wire [7:0] dq,
    inout  wire       rwds
);

    localparam CA_HALVES = 6;
    localparam DEPTH     = (1 << ADDR_BITS);

    reg [15:0] mem [0:DEPTH-1];

    reg [47:0] ca;
    reg [31:0] waddr;
    reg        is_read;
    reg [15:0] wr_word;
    reg [7:0]  dq_out;
    reg        dq_oe;
    reg        rwds_out;
    reg        rwds_oe;

    integer    h;          // half cycles since CS# went low
    integer    lat_h;      // half cycles of initial latency
    integer    d;          // half cycles since the data phase started
    reg        d_started;

    assign dq   = dq_oe   ? dq_out   : 8'bz;
    assign rwds = rwds_oe ? rwds_out : 1'bz;

    // One half cycle of CK.  `clk90` is already at its new level when the
    // always blocks below call this, so a high value means a rising edge.
    task automatic step;
        begin
            if (cs_n) begin
                h         = 0;
                ca        = 48'd0;
                dq_oe     = 1'b0;
                rwds_oe   = 1'b0;
                d_started = 1'b0;
                d         = 0;
            end else begin
                if (h < CA_HALVES) begin                    // ---- command/address, MSB byte first ----
                    ca       = {ca[39:0], dq};
                    dq_oe    = 1'b0;
                    rwds_oe  = 1'b1;
                    rwds_out = 1'b1;
                    if (h == CA_HALVES - 1) begin
                        waddr   = {ca[44:16], ca[2:0]};
                        is_read = ca[47];
                        // Applied latency is 2 x INIT_LATENCY clocks, i.e.
                        // 4 x INIT_LATENCY half cycles.
                        lat_h   = 4 * INIT_LATENCY;
                    end
                end else if (!d_started &&
                             (h < CA_HALVES + lat_h || clk90 !== 1'b1)) begin
                    // ---- initial latency; data starts on a rising edge ----
                    rwds_oe = 1'b0;
                    dq_oe   = 1'b0;
                end else if (!d_started) begin
                    // ---- first data edge ----
                    d_started = 1'b1;
                    d         = 1;          // next edge is byte B
                    if (is_read) begin
                        #(TCO_NS);
                        dq_oe  = 1'b1;
                        dq_out = mem[waddr[ADDR_BITS-1:0]][15:8];
                        `ifdef MODEL_DEBUG
                        $display("  [model] t=%0t RD  A addr=%h dq=%h",
                                 $time, waddr[ADDR_BITS-1:0], dq_out);
                        `endif
                    end else begin
                        wr_word[15:8] = dq;
                        `ifdef MODEL_DEBUG
                        $display("  [model] t=%0t WR  A addr=%h dq=%h",
                                 $time, waddr[ADDR_BITS-1:0], dq);
                        `endif
                    end
                end else if (is_read) begin
                    // ---- read byte B, then the next word's byte A ----
                    #(TCO_NS);
                    dq_oe = 1'b1;
                    if (d[0] == 1'b1) begin
                        dq_out = mem[waddr[ADDR_BITS-1:0]][7:0];
                        `ifdef MODEL_DEBUG
                        $display("  [model] t=%0t RD  B addr=%h dq=%h",
                                 $time, waddr[ADDR_BITS-1:0], dq_out);
                        `endif
                        waddr = waddr + 32'd1;
                    end else begin
                        dq_out = mem[waddr[ADDR_BITS-1:0]][15:8];
                        `ifdef MODEL_DEBUG
                        $display("  [model] t=%0t RD  A addr=%h dq=%h",
                                 $time, waddr[ADDR_BITS-1:0], dq_out);
                        `endif
                    end
                    d = d + 1;
                end else begin
                    // ---- write byte B ----
                    if (d[0] == 1'b1) begin
                        wr_word[7:0] = dq;
                        mem[waddr[ADDR_BITS-1:0]] = wr_word;
                        `ifdef MODEL_DEBUG
                        $display("  [model] t=%0t WR  B addr=%h word=%h",
                                 $time, waddr[ADDR_BITS-1:0], wr_word);
                        `endif
                        waddr = waddr + 32'd1;
                    end else begin
                        wr_word[15:8] = dq;
                        `ifdef MODEL_DEBUG
                        $display("  [model] t=%0t WR  A addr=%h dq=%h",
                                 $time, waddr[ADDR_BITS-1:0], dq);
                        `endif
                    end
                    d = d + 1;
                end
                h = h + 1;
            end
        end
    endtask

    always @(posedge clk90) step;
    always @(negedge clk90) step;

endmodule
