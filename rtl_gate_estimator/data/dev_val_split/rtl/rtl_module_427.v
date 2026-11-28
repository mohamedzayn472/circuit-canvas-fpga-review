module rtl_module_427 (
    input wire in_0,
    input wire in_1,
    input wire sel,
    output wire out_0
);
    assign out_0 = sel ? in_1 : in_0;
endmodule
