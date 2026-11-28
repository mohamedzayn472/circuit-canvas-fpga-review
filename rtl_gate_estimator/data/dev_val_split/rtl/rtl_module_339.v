module rtl_module_339 (
    input wire in_0,
    input wire in_1,
    output wire out_0
);
    wire w_0;
    wire w_1;
    wire w_2;
    assign w_0 = (in_0 | in_1);
    assign w_1 = (in_0 ^ in_0);
    assign w_2 = (w_0 ^ w_1);
    assign out_0 = (w_2 & w_0);
endmodule
