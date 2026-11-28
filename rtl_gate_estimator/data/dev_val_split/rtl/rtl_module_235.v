module rtl_module_235 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire [3:0] in_2,
    input wire [2:0] sel,
    output reg [3:0] out_0
);

    always @(*) begin
        case (sel)
            3'd0: begin
                out_0 = in_1 + in_2;
            end
            3'd1: begin
                out_0 = in_0 - in_1;
            end
            3'd2: begin
                out_0 = in_2 - in_1;
            end
            3'd3: begin
                out_0 = in_2 & in_0;
            end
            default: begin
                out_0 = 4'b0;
            end
        endcase
    end
endmodule
