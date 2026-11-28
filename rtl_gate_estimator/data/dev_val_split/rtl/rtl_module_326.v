module rtl_module_326 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    input wire in_3,
    input wire sel,
    output reg out_0
);

    always @(*) begin
        if (sel == 1'd0) begin
            out_0 = in_0 | in_1;
        end
        else if (sel == 1'd1) begin
            out_0 = in_1 & in_2;
        end
        else begin
            out_0 = 1'b0;
        end
    end
endmodule
