module rtl_module_387 (
    input wire [15:0] in_0,
    input wire [15:0] in_1,
    input wire [15:0] in_2,
    input wire [15:0] in_3,
    input wire [1:0] sel,
    output reg [15:0] out_0,
    output reg [15:0] out_1
);

    always @(*) begin
        case (sel)
            2'd0: begin
                out_0 = in_1 + in_0;
                out_1 = in_3 & in_1;
            end
            2'd1: begin
                out_0 = in_1 & in_2;
                out_1 = in_0 | in_3;
            end
            2'd2: begin
                out_0 = in_2 | in_3;
                out_1 = in_2 + in_3;
            end
            2'd3: begin
                out_0 = in_1 | in_3;
                out_1 = in_3 | in_2;
            end
            default: begin
                out_0 = 16'b0;
                out_1 = 16'b0;
            end
        endcase
    end
endmodule
