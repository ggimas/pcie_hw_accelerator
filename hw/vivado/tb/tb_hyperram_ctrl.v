// tb_hyperram_ctrl.v
// ---------------------------------------------------------------------------
// Testbench for hyperram_ctrl (single + burst read/write smoke test).
// ---------------------------------------------------------------------------
`timescale 1ns / 1ps

module tb_hyperram_ctrl;

    reg         sys_clk = 0;
    reg         rst_n   = 0;
    reg         req     = 0;
    reg         we      = 0;
    reg  [23:0] addr    = 0;
    reg  [15:0] wdata   = 0;
    reg         wdata_valid = 0;

    wire [15:0] rdata;
    wire        rvalid;
    wire        busy;
    wire        done;
    wire [3:0]  burst_cnt;

    wire        hr_cs_n;
    wire        hr_ck;
    wire        hr_ck_n;
    wire        hr_reset_n;
    wire [7:0]  hr_dq;
    wire        hr_rwds;

    // Minimal memory model: drives hr_rwds high during CA (refresh pending
    // test) and provides read data.  In a real testbench this would model
    // the full HyperRAM protocol.
    reg [7:0] mem_dq;
    reg       mem_rwds;
    reg       mem_oe;

    assign hr_dq   = mem_oe ? mem_dq   : 8'bz;
    assign hr_rwds = mem_oe ? mem_rwds : 1'bz;

    hyperram_ctrl #(.INIT_LATENCY(4), .BURST_LEN(2)) dut (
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
        .wdata_valid(wdata_valid),
        .rdata      (rdata),
        .rvalid     (rvalid),
        .busy       (busy),
        .done       (done),
        .burst_cnt  (burst_cnt)
    );

    always #5 sys_clk = ~sys_clk;

    initial begin
        rst_n = 0;
        mem_oe = 1;       // drive RWDS
        mem_rwds = 0;     // no refresh pending
        mem_dq = 8'h00;
        #20;
        rst_n = 1;
        #20;

        // --- Write burst (2 words) to address 0x000000 ---
        $display("[%0t] Starting WRITE burst", $time);
        @(posedge sys_clk);
        req   <= 1;
        we    <= 1;
        addr  <= 24'h000000;
        wdata <= 16'hABCD;
        @(posedge sys_clk);
        req   <= 0;
        wdata_valid <= 1;
        wait (done);
        $display("[%0t] WRITE burst done", $time);
        wdata_valid <= 0;

        #30;

        // --- Read burst (2 words) from address 0x000000 ---
        $display("[%0t] Starting READ burst", $time);
        mem_dq   = 8'h12;
        mem_rwds = 1'b1;
        @(posedge sys_clk);
        req  <= 1;
        we   <= 0;
        addr <= 24'h000000;
        @(posedge sys_clk);
        req  <= 0;
        wait (done);
        $display("[%0t] READ burst done, rdata=%h rvalid=%b", $time, rdata, rvalid);

        #30;
        $display("TEST COMPLETE");
        $finish;
    end

endmodule
