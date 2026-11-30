// tb_hyperram_ctrl.v
// ---------------------------------------------------------------------------
// Testbench for hyperram_ctrl (single read/write smoke test).
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_hyperram_ctrl;

    reg         sys_clk = 0;
    reg         rst_n   = 0;
    reg         req     = 0;
    reg         we      = 0;
    reg  [23:0] addr    = 0;
    reg  [15:0] wdata   = 0;

    wire [15:0] rdata;
    wire        rvalid;
    wire        busy;
    wire        done;

    // HyperRAM physical pins (simulated with a simple memory model).
    wire        hr_cs_n;
    wire        hr_ck;
    wire        hr_ck_n;
    wire        hr_reset_n;
    wire [7:0]  hr_dq;
    wire        hr_rwds;

    // Simple HyperRAM memory model: 256 x 16-bit.
    reg [15:0] mem [0:255];
    reg [7:0]  dq_drv;
    reg        rwds_drv;
    reg        dq_oe, rwds_oe;

    assign hr_dq   = dq_oe   ? dq_drv   : 8'bz;
    assign hr_rwds = rwds_oe ? rwds_drv : 1'bz;

    hyperram_ctrl #(.INIT_LATENCY(4)) dut (
        .sys_clk    (sys_clk),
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
        .rdata      (rdata),
        .rvalid     (rvalid),
        .busy       (busy),
        .done       (done)
    );

    // Clock: 100 MHz.
    always #5 sys_clk = ~sys_clk;

    // Simple memory model: on read, drive hr_dq with stored data after latency.
    // This is a minimal stub; a full model would handle CA phase, RWDS, etc.
    integer i;
    initial begin
        for (i = 0; i < 256; i = i + 1) mem[i] = 16'h0000;
        mem[0] = 16'hABCD;
        mem[1] = 16'h1234;
    end

    // Reset and stimulus.
    initial begin
        rst_n = 0;
        #20;
        rst_n = 1;
        #20;

        // Write 0x5678 to address 0x000002 (word 1).
        @(posedge sys_clk);
        req   <= 1;
        we    <= 1;
        addr  <= 24'h000002;
        wdata <= 16'h5678;
        @(posedge sys_clk);
        req   <= 0;
        wait (done);
        $display("WRITE done at %0t", $time);

        #20;

        // Read from address 0x000000 (word 0).
        @(posedge sys_clk);
        req  <= 1;
        we   <= 0;
        addr <= 24'h000000;
        @(posedge sys_clk);
        req  <= 0;
        wait (done);
        $display("READ done at %0t, rdata=%h rvalid=%b", $time, rdata, rvalid);

        #50;
        $display("TEST COMPLETE");
        $finish;
    end

endmodule
