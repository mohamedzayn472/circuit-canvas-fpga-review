module rtl_module_487 (
    input wire [7:0] in_0,
    input wire [7:0] in_1,
    input wire [7:0] in_2,
    input wire sel,
    output reg [7:0] out_0,
    output reg [7:0] out_1
);

    always @(*) begin
        case (sel)
            1'd0: begin
                out_0 = in_1 & in_0;
                out_1 = in_2 | in_1;
            end
            1'd1: begin
                out_0 = in_1 & in_0;
                out_1 = in_1 ^ in_0;
            end
            default: begin
                out_0 = 8'b0;
                out_1 = 8'b0;
            end
        endcase
    end
endmodule
