module rtl_module_383 (
    input wire [7:0] in_0,
    input wire [7:0] in_1,
    input wire [1:0] sel,
    output reg [7:0] out_0
);

    always @(*) begin
        case (sel)
            2'd0: begin
                out_0 = in_0 ^ in_1;
            end
            2'd1: begin
                out_0 = in_0 - in_1;
            end
            2'd2: begin
                out_0 = in_0 - in_1;
            end
            2'd3: begin
                out_0 = in_0 | in_1;
            end
            default: begin
                out_0 = 8'b0;
            end
        endcase
    end
endmodule
