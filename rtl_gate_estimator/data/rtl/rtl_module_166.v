module rtl_module_166 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    input wire in_3,
    input wire [1:0] sel,
    output reg out_0,
    output reg out_1
);

    always @(*) begin
        case (sel)
            2'd0: begin
                out_0 = in_3 & in_2;
                out_1 = in_2 | in_3;
            end
            2'd1: begin
                out_0 = in_3 ^ in_0;
                out_1 = in_1 ^ in_2;
            end
            2'd2: begin
                out_0 = in_2 | in_3;
                out_1 = in_2 | in_3;
            end
            default: begin
                out_0 = 1'b0;
                out_1 = 1'b0;
            end
        endcase
    end
endmodule
