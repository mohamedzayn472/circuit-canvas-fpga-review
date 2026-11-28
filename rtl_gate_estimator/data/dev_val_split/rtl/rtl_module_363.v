module rtl_module_363 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    output wire out_0
);
    wire w_0;
    wire w_1;
    wire w_2;
    assign w_0 = ((in_0 ^ in_2) ^ in_0);
    assign w_1 = (in_0 | (~in_2));
    assign w_2 = (~((~in_2) | in_0));
    assign out_0 = (~(in_2 & in_0));
endmodule
