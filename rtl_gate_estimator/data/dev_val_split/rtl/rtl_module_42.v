module rtl_module_42 (
    input wire in_0,
    input wire in_1,
    input wire [2:0] sel,
    output reg out_0
);

    always @(*) begin
        case (sel)
            3'd0: begin
                out_0 = in_0 | in_1;
            end
            3'd1: begin
                out_0 = in_1 | in_0;
            end
            3'd2: begin
                out_0 = in_0 & in_1;
            end
            3'd3: begin
                out_0 = in_0 ^ in_1;
            end
            3'd4: begin
                out_0 = in_1 | in_0;
            end
            default: begin
                out_0 = 1'b0;
            end
        endcase
    end
endmodule
