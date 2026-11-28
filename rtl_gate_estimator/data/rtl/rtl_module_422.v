module rtl_module_422 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    output wire [1:0] out_0
);
    assign out_0 = {in_0[1:1], in_1[0:0]};
endmodule
