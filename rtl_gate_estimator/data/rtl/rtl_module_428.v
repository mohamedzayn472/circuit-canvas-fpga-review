module rtl_module_428 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    input wire sel,
    output wire [1:0] out_0
);
    assign out_0 = sel ? in_1 : in_0;
endmodule
