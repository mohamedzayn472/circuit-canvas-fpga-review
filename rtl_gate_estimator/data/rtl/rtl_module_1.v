module rtl_module_1 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    output wire out_0
);
    wire w_0;
    assign w_0 = (in_0 & in_0);
    assign out_0 = (in_1 & w_0);
endmodule
