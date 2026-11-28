module rtl_module_318 (
    input wire in_0,
    input wire in_1,
    output wire out_0
);
    wire w_0;
    wire w_1;
    assign w_0 = ((in_0 & in_0) & in_0);
    assign w_1 = (w_0 & in_0);
    assign out_0 = (in_0 ^ in_1);
endmodule
