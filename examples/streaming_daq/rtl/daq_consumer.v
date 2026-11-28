// Downstream consumer with programmable periodic stall bursts and sequence verification
module daq_consumer #(
    parameter integer DATA_WIDTH = 16,
    parameter integer STALL_PERIOD = 128,
    parameter integer STALL_BURST_CYCLES = 36
) (
    input  wire                  clk,
    input  wire                  rst_n,
    input  wire                  enable,
    input  wire                  stall_inject,
    input  wire                  fifo_empty,
    output wire                  fifo_rd_en,
    input  wire [DATA_WIDTH-1:0] fifo_rd_data,
    input  wire                  fifo_rd_valid,
    output reg  [31:0]           emitted_count,
    output reg  [31:0]           stall_cycles,
    output reg  [31:0]           seq_error_count,
    output reg  [DATA_WIDTH-1:0] last_emitted_data,
    output wire                  stall_active
);
    reg [7:0] burst_phase;
    reg [DATA_WIDTH-1:0] expected_seq;
    // Pipeline EBR/FIFO read output before 16-bit equality compare to meet 100 MHz timing
    reg [DATA_WIDTH-1:0] pipe_data;
    reg                  pipe_valid;

    wire periodic_stall = enable && (burst_phase < STALL_BURST_CYCLES[7:0]);
    assign stall_active = stall_inject || periodic_stall;
    assign fifo_rd_en   = enable && !stall_active && !fifo_empty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            burst_phase       <= 8'd0;
            expected_seq      <= {DATA_WIDTH{1'b0}};
            pipe_data         <= {DATA_WIDTH{1'b0}};
            pipe_valid        <= 1'b0;
            emitted_count     <= 32'd0;
            stall_cycles      <= 32'd0;
            seq_error_count   <= 32'd0;
            last_emitted_data <= {DATA_WIDTH{1'b0}};
        end else begin
            pipe_valid <= fifo_rd_valid;
            if (fifo_rd_valid) begin
                pipe_data <= fifo_rd_data;
            end

            if (enable) begin
                burst_phase <= (burst_phase == (STALL_PERIOD - 1)) ? 8'd0 : (burst_phase + 8'd1);
                if (stall_active) begin
                    stall_cycles <= stall_cycles + 32'd1;
                end
            end else begin
                burst_phase <= 8'd0;
            end

            if (pipe_valid) begin
                emitted_count     <= emitted_count + 32'd1;
                last_emitted_data <= pipe_data;
                if (pipe_data != expected_seq) begin
                    seq_error_count <= seq_error_count + 32'd1;
                    expected_seq    <= pipe_data + {{(DATA_WIDTH-1){1'b0}}, 1'b1};
                end else begin
                    expected_seq    <= expected_seq + {{(DATA_WIDTH-1){1'b0}}, 1'b1};
                end
            end
        end
    end
endmodule
