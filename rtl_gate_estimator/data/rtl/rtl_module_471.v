module rtl_module_471 (
    input wire in_0,
    input wire in_1,
    input wire sel,
    output reg out_0,
    output reg out_1
);

    always @(*) begin
        case (sel)
            1'd0: begin
                out_0 = in_1 ^ in_0;
                out_1 = in_1 ^ in_0;
            end
            1'd1: begin
                out_0 = in_1 | in_0;
                out_1 = in_0 ^ in_1;
            end
            default: begin
                out_0 = 1'b0;
                out_1 = 1'b0;
            end
        endcase
    end
endmodule
