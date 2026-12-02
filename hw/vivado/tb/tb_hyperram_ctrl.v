// tb_hyperram_ctrl.v
// ---------------------------------------------------------------------------
// Self-checking testbench for hyperram_ctrl.
//
// Writes a four-word burst, checks what the device model actually stored,
// reads it back through the controller and compares.  Two addresses are used
// so the CA address decode is exercised, not just one aligned location.
//
// Run in both I/O modes:
//   xvlog -d USE_DDR tb/hyperram_model.v tb/tb_hyperram_ctrl.v src/hyperram_ctrl.v
//   xelab tb_hyperram_ctrl glbl -L unisims_ver
//
// With USE_DDR undefined the controller uses its behavioural IDDR/ODDR
// stand-ins; with it defined the real primitives are instantiated.  The two
// must behave identically, which is the point of running both.
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

`ifdef USE_DDR
  `define DDR_SEL 1
`else
  `define DDR_SEL 0
`endif

module tb_hyperram_ctrl;

    localparam INIT_LATENCY = 7;
    localparam BURST_LEN    = 4;
    localparam L            = 2 * INIT_LATENCY;   // applied latency, in clocks
    localparam BASE         = 24'h000010;
    localparam BASE2        = 24'h000123;

    reg sys_clk     = 1'b0;
    reg sys_clk_90  = 1'b0;
    reg sys_clk_180 = 1'b0;
    reg rst_n      = 1'b0;

    reg         req         = 1'b0;
    reg         we          = 1'b0;
    reg  [23:0] addr        = 24'd0;
    reg  [15:0] wdata       = 16'd0;
    reg         wdata_valid = 1'b0;

    wire [15:0] rdata;
    wire        rvalid;
    wire        busy;
    wire        done;
    wire        error;
    wire [3:0]  burst_cnt;

    wire        hr_cs_n;
    wire        hr_ck;
    wire        hr_ck_n;
    wire        hr_reset_n;
    wire [7:0]  hr_dq;
    wire        hr_rwds;

    integer    errors = 0;
    integer    rd_n   = 0;
    integer    i;
    reg [15:0] rd_cap [0:15];
    reg [15:0] exp    [0:15];

    hyperram_ctrl #(
        .INIT_LATENCY  (INIT_LATENCY),
        .BURST_LEN     (BURST_LEN),
        .USE_IDDR_ODDR (`DDR_SEL),
        .BURST_TYPE    (1),
        .RESET_CYCLES  (24)
    ) dut (
        .sys_clk     (sys_clk),
        .sys_clk_90  (sys_clk_90),
        .sys_clk_180 (sys_clk_180),
        .rst_n      (rst_n),
        .hr_cs_n    (hr_cs_n),
        .hr_ck      (hr_ck),
        .hr_ck_n    (hr_ck_n),
        .hr_reset_n (hr_reset_n),
        .hr_dq      (hr_dq),
        .hr_rwds    (hr_rwds),
        .req        (req),
        .we         (we),
        .addr       (addr),
        .wdata      (wdata),
        .wdata_valid(wdata_valid),
        .rdata      (rdata),
        .rvalid     (rvalid),
        .busy       (busy),
        .done       (done),
        .error      (error),
        .burst_cnt  (burst_cnt)
    );

    hyperram_model #(
        .INIT_LATENCY (INIT_LATENCY),
        .ADDR_BITS    (12),
        .TCO_NS       (1.0)
    ) u_model (
        .clk90 (sys_clk_90),
        .cs_n  (hr_cs_n),
        .dq    (hr_dq),
        .rwds  (hr_rwds)
    );

    // Three clocks, written out explicitly so each phase is exact:
    //
    //   t = 2.5   sys_clk posedge   (launch A)
    //   t = 5.0   CK rising edge    (device samples A: mid-byte)
    //   t = 7.5   sys_clk negedge   (launch B), 180 deg capture rising edge
    //   t = 10.0  CK falling edge   (device samples B: mid-byte)
    //
    // CK (sys_clk_90) is a quarter period behind sys_clk and the capture
    // clock (sys_clk_180) half a period behind, so:
    //   - the device's CK edges fall in the middle of the bytes the host
    //     launches (write direction, center aligned);
    //   - the capture edges fall in the middle of the bytes the device
    //     launches on CK (read direction, edge aligned plus tCKD).
    initial begin
        sys_clk     = 1'b0;
        sys_clk_90  = 1'b0;
        sys_clk_180 = 1'b0;
        forever begin
            #2.5 sys_clk     = 1'b1; sys_clk_180 = 1'b0;
            #2.5 sys_clk_90  = 1'b1;
            #2.5 sys_clk     = 1'b0; sys_clk_180 = 1'b1;
            #2.5 sys_clk_90  = 1'b0;
        end
    end

    // Capture the read stream as it comes out of the controller.
    always @(posedge sys_clk)
        if (rvalid) begin
            rd_cap[rd_n] = rdata;
            rd_n = rd_n + 1;
        end

    // -----------------------------------------------------------------------
    // Bus tasks.  Stimulus is driven on the falling edge so it is stable at
    // the next rising edge, which is where the controller samples it.
    // -----------------------------------------------------------------------
    task do_write;
        input [23:0] a;
        input [15:0] d0, d1, d2, d3;
        begin
            @(negedge sys_clk);
            req         = 1'b1;
            we          = 1'b1;
            addr        = a;
            wdata       = d0;
            wdata_valid = 1'b1;

            @(negedge sys_clk);
            req = 1'b0;

            // req is sampled at the posedge between those two falling edges
            // (call it P0).  With the forwarded CK the first data word is
            // sampled at P0 + 3 + L, where L = 2*INIT_LATENCY clocks is the
            // applied latency (the device signals 2x during CA).  Word k is
            // sampled at P0 + 3 + L + k, so d1..d3 are driven on the negedge
            // just before each of those posedges.
            repeat (3 + 2 * INIT_LATENCY) @(negedge sys_clk);
            wdata = d1;
            @(negedge sys_clk); wdata = d2;
            @(negedge sys_clk); wdata = d3;

            wait (done);
            // done fires when the controller raises CS#, which is one cycle
            // before the device samples the final byte of the burst.  Let the
            // CK edge complete the write before returning.
            repeat (2) @(negedge sys_clk);
            wdata_valid = 1'b0;
        end
    endtask

    task do_read;
        input [23:0] a;
        begin
            rd_n = 0;
            @(negedge sys_clk);
            req  = 1'b1;
            we   = 1'b0;
            addr = a;
            @(negedge sys_clk);
            req = 1'b0;
            wait (done);
            @(negedge sys_clk);
        end
    endtask

    // -----------------------------------------------------------------------
    // Test sequence.
    // -----------------------------------------------------------------------
    initial begin
        for (i = 0; i < 16; i = i + 1) u_model.mem[i] = 16'h0000;

        if (`DDR_SEL)
            $display("== hyperram_ctrl test, USE_IDDR_ODDR=1 (IDDR/ODDR) ==");
        else
            $display("== hyperram_ctrl test, USE_IDDR_ODDR=0 (behavioural) ==");

        #150;                 // glbl releases GSR at 100 ns
        rst_n = 1'b1;
        wait (hr_reset_n === 1'b1);
        repeat (4) @(posedge sys_clk);

        // ---- burst write, then check what the device stored ----
        // Deliberately not palindromic: a byte-order mistake shows up.
        exp[0] = 16'h1122; exp[1] = 16'h3344;
        exp[2] = 16'h5566; exp[3] = 16'h7788;
        do_write(BASE, exp[0], exp[1], exp[2], exp[3]);

        for (i = 0; i < BURST_LEN; i = i + 1) begin
            if (u_model.mem[BASE + i] !== exp[i]) begin
                $display("FAIL write: mem[%h]=%h expected %h",
                         BASE + i, u_model.mem[BASE + i], exp[i]);
                errors = errors + 1;
            end
        end
        $display("write burst at %h stored: %h %h %h %h", BASE,
                 u_model.mem[BASE], u_model.mem[BASE+1],
                 u_model.mem[BASE+2], u_model.mem[BASE+3]);

        // ---- read it back through the controller ----
        do_read(BASE);
        for (i = 0; i < BURST_LEN; i = i + 1) begin
            if (rd_n <= i || rd_cap[i] !== exp[i]) begin
                $display("FAIL read word %0d: got %h expected %h",
                         i, (rd_n > i) ? rd_cap[i] : 16'hxxxx, exp[i]);
                errors = errors + 1;
            end
        end
        $display("read  burst at %h returned: %h %h %h %h", BASE,
                 rd_cap[0], rd_cap[1], rd_cap[2], rd_cap[3]);

        // ---- second address, unaligned word index, to check CA decode ----
        exp[0] = 16'hA501; exp[1] = 16'h5A02;
        exp[2] = 16'h0F03; exp[3] = 16'hF004;
        do_write(BASE2, exp[0], exp[1], exp[2], exp[3]);

        do_read(BASE2);
        for (i = 0; i < BURST_LEN; i = i + 1) begin
            if (rd_n <= i || rd_cap[i] !== exp[i]) begin
                $display("FAIL read@%h word %0d: got %h expected %h",
                         BASE2, i, (rd_n > i) ? rd_cap[i] : 16'hxxxx, exp[i]);
                errors = errors + 1;
            end
        end
        $display("read  burst at %h returned: %h %h %h %h", BASE2,
                 rd_cap[0], rd_cap[1], rd_cap[2], rd_cap[3]);

        // ---- the first burst must still be intact ----
        do_read(BASE);
        for (i = 0; i < BURST_LEN; i = i + 1) begin
            if (rd_n <= i ||
                rd_cap[i] !== ((i == 0) ? 16'h1122 :
                               (i == 1) ? 16'h3344 :
                               (i == 2) ? 16'h5566 : 16'h7788)) begin
                $display("FAIL reread word %0d: got %h", i,
                         (rd_n > i) ? rd_cap[i] : 16'hxxxx);
                errors = errors + 1;
            end
        end

        if (errors == 0) $display("TEST PASSED");
        else             $display("TEST FAILED: %0d error(s)", errors);
        $finish;
    end

    // Watchdog.
    initial begin
        #200000;
        $display("TEST FAILED: timeout");
        $finish;
    end

endmodule
