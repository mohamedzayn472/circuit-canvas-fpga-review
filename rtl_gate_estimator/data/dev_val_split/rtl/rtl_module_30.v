module rtl_module_30 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire sel,
    output wire [3:0] out_0
);
    assign out_0 = sel ? in_1 : in_0;
endmodule
