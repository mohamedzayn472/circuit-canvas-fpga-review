module rtl_module_468 (
    input wire in_0,
    input wire in_1,
    input wire [1:0] sel,
    output reg out_0
);

    always @(*) begin
        case (sel)
            2'd0: begin
                out_0 = in_1 & in_0;
            end
            2'd1: begin
                out_0 = in_0 ^ in_1;
            end
            2'd2: begin
                out_0 = in_1 & in_0;
            end
            default: begin
                out_0 = 1'b0;
            end
        endcase
    end
endmodule
