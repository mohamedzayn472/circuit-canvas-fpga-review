module rtl_module_490 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    output wire [3:0] out_0
);
    assign out_0 = ~(in_0 & in_1);
endmodule
