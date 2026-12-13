// Top-level streaming data-acquisition subsystem for ECP5 synthesis & PnR
// Hosted equivalence control: default FIFO depth remains 16 entries.
module streaming_daq_top #(
    parameter integer DATA_WIDTH = 16,
    parameter integer ADDR_WIDTH = 4,
    parameter integer SAMPLE_INTERVAL_CYCLES = 2,
    parameter integer NON_STALLABLE = 1,
    parameter integer STALL_PERIOD = 128,
    parameter integer STALL_BURST_CYCLES = 36
) (
    input  wire        clk_sys,
    input  wire        rst_n,
    input  wire        acq_enable,
    input  wire        ext_stall_in,
    input  wire [2:0]  stat_sel,
    output reg  [15:0] stat_out,
    output wire        fifo_full_led,
    output wire        fifo_empty_led,
    output reg         overflow_sticky,
    output reg         seq_err_sticky
);
    wire                  sample_valid;
    wire [DATA_WIDTH-1:0] sample_data;
    wire                  overflow_pulse;
    wire                  stall_pulse;

    wire                  fifo_rd_en;
    wire [DATA_WIDTH-1:0] fifo_rd_data;
    wire                  fifo_rd_valid;
    wire                  fifo_full;
    wire                  fifo_empty;
    wire [ADDR_WIDTH:0]   fifo_count;

    wire [31:0]           emitted_count;
    wire [31:0]           stall_cycles;
    wire [31:0]           seq_error_count;
    wire [DATA_WIDTH-1:0] last_emitted_data;
    wire                  consumer_stall_active;

    reg [31:0] accepted_count;
    reg [31:0] overflow_count;
    reg [31:0] src_stall_count;

    sample_gen #(
        .DATA_WIDTH(DATA_WIDTH),
        .SAMPLE_INTERVAL_CYCLES(SAMPLE_INTERVAL_CYCLES),
        .NON_STALLABLE(NON_STALLABLE)
    ) u_sample_gen (
        .clk(clk_sys),
        .rst_n(rst_n),
        .enable(acq_enable),
        .fifo_full(fifo_full),
        .sample_valid(sample_valid),
        .sample_data(sample_data),
        .overflow_pulse(overflow_pulse),
        .stall_pulse(stall_pulse)
    );

    sync_fifo #(
        .DATA_WIDTH(DATA_WIDTH),
        .ADDR_WIDTH(ADDR_WIDTH)
    ) u_sync_fifo (
        .clk(clk_sys),
        .rst_n(rst_n),
        .wr_en(sample_valid),
        .wr_data(sample_data),
        .rd_en(fifo_rd_en),
        .rd_data(fifo_rd_data),
        .rd_valid(fifo_rd_valid),
        .full(fifo_full),
        .empty(fifo_empty),
        .count(fifo_count)
    );

    daq_consumer #(
        .DATA_WIDTH(DATA_WIDTH),
        .STALL_PERIOD(STALL_PERIOD),
        .STALL_BURST_CYCLES(STALL_BURST_CYCLES)
    ) u_daq_consumer (
        .clk(clk_sys),
        .rst_n(rst_n),
        .enable(acq_enable),
        .stall_inject(ext_stall_in),
        .fifo_empty(fifo_empty),
        .fifo_rd_en(fifo_rd_en),
        .fifo_rd_data(fifo_rd_data),
        .fifo_rd_valid(fifo_rd_valid),
        .emitted_count(emitted_count),
        .stall_cycles(stall_cycles),
        .seq_error_count(seq_error_count),
        .last_emitted_data(last_emitted_data),
        .stall_active(consumer_stall_active)
    );

    assign fifo_full_led  = fifo_full;
    assign fifo_empty_led = fifo_empty;

    always @(posedge clk_sys or negedge rst_n) begin
        if (!rst_n) begin
            accepted_count  <= 32'd0;
            overflow_count  <= 32'd0;
            src_stall_count <= 32'd0;
            overflow_sticky <= 1'b0;
            seq_err_sticky  <= 1'b0;
            stat_out        <= 16'd0;
        end else begin
            if (sample_valid) begin
                accepted_count <= accepted_count + 32'd1;
            end
            if (overflow_pulse) begin
                overflow_count  <= overflow_count + 32'd1;
                overflow_sticky <= 1'b1;
            end
            if (stall_pulse) begin
                src_stall_count <= src_stall_count + 32'd1;
            end
            if (seq_error_count != 32'd0) begin
                seq_err_sticky <= 1'b1;
            end

            case (stat_sel)
                3'd0: stat_out <= accepted_count[15:0];
                3'd1: stat_out <= emitted_count[15:0];
                3'd2: stat_out <= overflow_count[15:0];
                3'd3: stat_out <= stall_cycles[15:0];
                3'd4: stat_out <= seq_error_count[15:0];
                3'd5: stat_out <= last_emitted_data[15:0];
                3'd6: stat_out <= {{(16-(ADDR_WIDTH+1)){1'b0}}, fifo_count};
                default: stat_out <= {14'd0, consumer_stall_active, acq_enable};
            endcase
        end
    end
endmodule
