`timescale 1ns/1ps

module tb_streaming_daq;
    reg clk_sys = 1'b0;
    always #5 clk_sys = ~clk_sys;

    reg        rst_n;
    reg        acq_enable;
    reg        ext_stall_in;
    reg  [2:0] stat_sel;

    // -------------------------------------------------------------------------
    // Part 1: Full-subsystem check (streaming_daq_top ties acq_enable to both
    // sample_gen.enable and daq_consumer.enable, so deasserting acq_enable
    // freezes FIFO occupancy cleanly at 1 rather than draining).
    // -------------------------------------------------------------------------
    wire [15:0] stat_a;
    wire full_a, empty_a, ovf_a, seqerr_a;
    streaming_daq_top #(
        .DATA_WIDTH(16),
        .ADDR_WIDTH(4),
        .SAMPLE_INTERVAL_CYCLES(2),
        .NON_STALLABLE(1),
        .STALL_PERIOD(128),
        .STALL_BURST_CYCLES(36)
    ) dut_a (
        .clk_sys(clk_sys),
        .rst_n(rst_n),
        .acq_enable(acq_enable),
        .ext_stall_in(ext_stall_in),
        .stat_sel(stat_sel),
        .stat_out(stat_a),
        .fifo_full_led(full_a),
        .fifo_empty_led(empty_a),
        .overflow_sticky(ovf_a),
        .seq_err_sticky(seqerr_a)
    );

    wire [15:0] stat_b;
    wire full_b, empty_b, ovf_b, seqerr_b;
    streaming_daq_top #(
        .DATA_WIDTH(16),
        .ADDR_WIDTH(9),
        .SAMPLE_INTERVAL_CYCLES(2),
        .NON_STALLABLE(1),
        .STALL_PERIOD(128),
        .STALL_BURST_CYCLES(36)
    ) dut_b (
        .clk_sys(clk_sys),
        .rst_n(rst_n),
        .acq_enable(acq_enable),
        .ext_stall_in(ext_stall_in),
        .stat_sel(stat_sel),
        .stat_out(stat_b),
        .fifo_full_led(full_b),
        .fifo_empty_led(empty_b),
        .overflow_sticky(ovf_b),
        .seq_err_sticky(seqerr_b)
    );

    // -------------------------------------------------------------------------
    // Part 2: Decoupled drain verification (ADDR_WIDTH=9) proving sync_fifo +
    // daq_consumer drain completely to occ == 0 and emitted == accepted when
    // sample generation stops while the consumer stays enabled.
    // -------------------------------------------------------------------------
    reg gen_enable;
    reg cons_enable;
    wire        dr_s_valid, dr_ovf_pulse, dr_stall_pulse;
    wire [15:0] dr_s_data, dr_fifo_rdata;
    wire        dr_fifo_rvalid, dr_fifo_full, dr_fifo_empty, dr_fifo_rd_en, dr_cons_stall;
    wire [9:0]  dr_fifo_count;
    wire [31:0] dr_emitted, dr_stalls, dr_seq_err;
    wire [15:0] dr_last_data;
    reg  [31:0] dr_accepted;
    reg  [31:0] dr_overflow;

    sample_gen #(
        .DATA_WIDTH(16),
        .SAMPLE_INTERVAL_CYCLES(2),
        .NON_STALLABLE(1)
    ) u_dr_gen (
        .clk(clk_sys),
        .rst_n(rst_n),
        .enable(gen_enable),
        .fifo_full(dr_fifo_full),
        .sample_valid(dr_s_valid),
        .sample_data(dr_s_data),
        .overflow_pulse(dr_ovf_pulse),
        .stall_pulse(dr_stall_pulse)
    );

    sync_fifo #(
        .DATA_WIDTH(16),
        .ADDR_WIDTH(9)
    ) u_dr_fifo (
        .clk(clk_sys),
        .rst_n(rst_n),
        .wr_en(dr_s_valid),
        .wr_data(dr_s_data),
        .rd_en(dr_fifo_rd_en),
        .rd_data(dr_fifo_rdata),
        .rd_valid(dr_fifo_rvalid),
        .full(dr_fifo_full),
        .empty(dr_fifo_empty),
        .count(dr_fifo_count)
    );

    daq_consumer #(
        .DATA_WIDTH(16),
        .STALL_PERIOD(128),
        .STALL_BURST_CYCLES(36)
    ) u_dr_cons (
        .clk(clk_sys),
        .rst_n(rst_n),
        .enable(cons_enable),
        .stall_inject(1'b0),
        .fifo_empty(dr_fifo_empty),
        .fifo_rd_en(dr_fifo_rd_en),
        .fifo_rd_data(dr_fifo_rdata),
        .fifo_rd_valid(dr_fifo_rvalid),
        .emitted_count(dr_emitted),
        .stall_cycles(dr_stalls),
        .seq_error_count(dr_seq_err),
        .last_emitted_data(dr_last_data),
        .stall_active(dr_cons_stall)
    );

    always @(posedge clk_sys or negedge rst_n) begin
        if (!rst_n) begin
            dr_accepted <= 32'd0;
            dr_overflow <= 32'd0;
        end else begin
            if (dr_s_valid)  dr_accepted <= dr_accepted + 32'd1;
            if (dr_ovf_pulse) dr_overflow <= dr_overflow + 32'd1;
        end
    end

    integer i;
    reg [15:0] acc_a, em_a, ovf_cnt_a, stall_a, occ_a;
    reg [15:0] acc_b, em_b, ovf_cnt_b, stall_b, occ_b;

    task read_stat(input [2:0] sel, output [15:0] val_a, output [15:0] val_b);
        begin
            stat_sel = sel;
            @(posedge clk_sys);
            #1;
            val_a = stat_a;
            val_b = stat_b;
        end
    endtask

    initial begin
        rst_n        = 1'b0;
        acq_enable   = 1'b0;
        gen_enable   = 1'b0;
        cons_enable  = 1'b0;
        ext_stall_in = 1'b0;
        stat_sel     = 3'd0;

        repeat (5) @(posedge clk_sys);
        rst_n       = 1'b1;
        acq_enable  = 1'b1;
        gen_enable  = 1'b1;
        cons_enable = 1'b1;

        // Run 4 periodic burst windows (4 * 128 = 512 cycles)
        repeat (512) @(posedge clk_sys);

        // Freeze top-level DUTs (stops both generator & consumer) and drain decoupled DUT
        acq_enable = 1'b0;
        gen_enable = 1'b0;
        for (i = 0; i < 64; i = i + 1) @(posedge clk_sys);
        cons_enable = 1'b0;

        read_stat(3'd0, acc_a, acc_b);
        read_stat(3'd1, em_a, em_b);
        read_stat(3'd2, ovf_cnt_a, ovf_cnt_b);
        read_stat(3'd3, stall_a, stall_b);
        read_stat(3'd6, occ_a, occ_b);

        $display("SIM_A_DEPTH16_FREEZE: accepted=%0d emitted=%0d overflow=%0d stalls=%0d occ=%0d seq_err=%0d",
                 acc_a, em_a, ovf_cnt_a, stall_a, occ_a, seqerr_a);
        $display("SIM_B_DEPTH512_FREEZE: accepted=%0d emitted=%0d overflow=%0d stalls=%0d occ=%0d seq_err=%0d",
                 acc_b, em_b, ovf_cnt_b, stall_b, occ_b, seqerr_b);
        $display("SIM_B_DEPTH512_DRAINED: accepted=%0d emitted=%0d overflow=%0d stalls=%0d occ=%0d empty=%0d seq_err=%0d",
                 dr_accepted, dr_emitted, dr_overflow, dr_stalls, dr_fifo_count, dr_fifo_empty, dr_seq_err);

        if (ovf_cnt_a == 0 || !ovf_a) begin
            $display("FAIL: Expected depth-16 baseline to overflow during 36-cycle stall burst.");
            $fatal(1);
        end
        if (ovf_cnt_b != 0 || ovf_b) begin
            $display("FAIL: Expected depth-512 EBR candidate to have 0 overflows, got %0d.", ovf_cnt_b);
            $fatal(1);
        end
        if (seqerr_a || seqerr_b || dr_seq_err != 0) begin
            $display("FAIL: Sequence ordering error detected.");
            $fatal(1);
        end
        if (acc_a != em_a + occ_a || acc_b != em_b + occ_b) begin
            $display("FAIL: Freeze count conservation failed.");
            $fatal(1);
        end
        if (occ_b != 16'd1) begin
            $display("FAIL: Expected frozen streaming_daq_top occupancy 1, got %0d.", occ_b);
            $fatal(1);
        end
        if (dr_fifo_count != 0 || !dr_fifo_empty || dr_emitted != dr_accepted || dr_overflow != 0) begin
            $display("FAIL: Expected decoupled FIFO to drain completely to occ=0 and emitted==accepted.");
            $fatal(1);
        end
        if (stall_b == 0 || dr_stalls == 0) begin
            $display("FAIL: Expected nonzero stall cycles.");
            $fatal(1);
        end

        $display("PASS: tb_streaming_daq verified depth-16 loss, freeze conservation (occ=1), and full drain (occ=0).");
        $finish;
    end
endmodule
