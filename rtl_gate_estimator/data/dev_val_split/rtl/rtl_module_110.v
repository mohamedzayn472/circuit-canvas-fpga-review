module rtl_module_110 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    input wire in_3,
    input wire in_4,
    output wire out_0,
    output wire out_1,
    output wire out_2,
    output wire out_3
);

    wire sig_0;
    wire sig_1;

    assign sig_0 = (~(in_4 | (~(in_1 | in_4))));
    assign sig_1 = (~(((~(~(in_4 & (~in_2)))) ^ in_3) | in_0));
    assign out_0 = (in_3 & sig_0);
    assign out_1 = (~((in_4 ^ in_4) & in_4));
    assign out_2 = (sig_0 & ((~(sig_0 & sig_1)) | in_4));
    assign out_3 = (sig_1 ^ (~(in_4 & (in_4 & sig_0))));
endmodule
