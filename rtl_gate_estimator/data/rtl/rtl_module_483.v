module rtl_module_483 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    output wire [1:0] out_0
);
    assign out_0 = ~(in_0 | in_1);
endmodule
