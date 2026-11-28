module rtl_module_41 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    input wire [1:0] in_2,
    output wire [1:0] out_0,
    output wire [1:0] out_1,
    output wire [1:0] out_2
);
    assign out_0 = {in_0[1:1], in_1[0:0]};
    assign out_1 = in_1;
    assign out_2 = 2'b0;
endmodule
