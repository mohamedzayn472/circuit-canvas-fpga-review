module rtl_module_385 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    input wire in_3,
    output wire out_0
);
    wire w_0;
    wire w_1;
    wire w_2;
    assign w_0 = (in_3 & in_0);
    assign w_1 = (~(in_1 | in_0));
    assign w_2 = (~((~w_1) & w_0));
    assign out_0 = (w_0 ^ in_3);
endmodule
