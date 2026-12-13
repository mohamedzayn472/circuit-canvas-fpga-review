// Deterministic streaming ADC/sensor sample generator
module sample_gen #(
    parameter integer DATA_WIDTH = 16,
    parameter integer SAMPLE_INTERVAL_CYCLES = 2,
    parameter integer NON_STALLABLE = 1
) (
    input  wire                  clk,
    input  wire                  rst_n,
    input  wire                  enable,
    input  wire                  fifo_full,
    output reg                   sample_valid,
    output reg  [DATA_WIDTH-1:0] sample_data,
    output reg                   overflow_pulse,
    output reg                   stall_pulse
);
    reg [7:0] cadence_cnt;
    reg [DATA_WIDTH-1:0] next_sample;

    wire cadence_hit = (SAMPLE_INTERVAL_CYCLES <= 1) ? 1'b1 : (cadence_cnt == (SAMPLE_INTERVAL_CYCLES - 1));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cadence_cnt    <= 8'd0;
            next_sample    <= {DATA_WIDTH{1'b0}};
            sample_valid   <= 1'b0;
            sample_data    <= {DATA_WIDTH{1'b0}};
            overflow_pulse <= 1'b0;
            stall_pulse    <= 1'b0;
        end else begin
            sample_valid   <= 1'b0;
            overflow_pulse <= 1'b0;
            stall_pulse    <= 1'b0;

            if (enable) begin
                if (NON_STALLABLE != 0) begin
                    // Non-stallable sensor cadence: advances regardless of FIFO backpressure
                    cadence_cnt <= cadence_hit ? 8'd0 : (cadence_cnt + 8'd1);
                    if (cadence_hit) begin
                        if (fifo_full) begin
                            overflow_pulse <= 1'b1;
                        end else begin
                            sample_valid <= 1'b1;
                            sample_data  <= next_sample;
                            next_sample  <= next_sample + {{(DATA_WIDTH-1){1'b0}}, 1'b1};
                        end
                    end
                end else begin
                    // Backpressured stream: holds sample cadence when FIFO is full
                    if (!fifo_full) begin
                        cadence_cnt <= cadence_hit ? 8'd0 : (cadence_cnt + 8'd1);
                        if (cadence_hit) begin
                            sample_valid <= 1'b1;
                            sample_data  <= next_sample;
                            next_sample  <= next_sample + {{(DATA_WIDTH-1){1'b0}}, 1'b1};
                        end
                    end else if (cadence_hit) begin
                        stall_pulse <= 1'b1;
                    end
                end
            end else begin
                cadence_cnt <= 8'd0;
            end
        end
    end
endmodule
