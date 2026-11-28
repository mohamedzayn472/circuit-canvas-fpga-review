module rtl_module_58 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    output wire out_0,
    output wire out_1
);

    wire sig_0;
    wire sig_1;
    wire sig_2;

    assign sig_0 = (~(~((~(in_1 | in_0)) & in_2)));
    assign sig_1 = ((~(~(sig_0 & (~(~(sig_0 ^ in_0)))))) | in_1);
    assign sig_2 = ((in_0 & ((~sig_1) ^ sig_0)) & sig_0);
    assign out_0 = (~(in_1 | (sig_1 ^ sig_0)));
    assign out_1 = (sig_2 ^ sig_0);
endmodule
