module rtl_module_412 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    input wire [1:0] sel,
    output reg out_0
);

    always @(*) begin
        if (sel == 2'd0) begin
            out_0 = in_0 ^ in_1;
        end
        else if (sel == 2'd1) begin
            out_0 = in_2 | in_1;
        end
        else if (sel == 2'd2) begin
            out_0 = in_0 | in_2;
        end
        else if (sel == 2'd3) begin
            out_0 = in_1 & in_0;
        end
        else begin
            out_0 = 1'b0;
        end
    end
endmodule
