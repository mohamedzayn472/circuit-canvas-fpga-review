module rtl_module_54 (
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
    wire sig_2;
    wire sig_3;
    wire sig_4;
    wire sig_5;

    assign sig_0 = (~((((in_3 ^ ((~(in_2 | in_2)) & in_2)) ^ in_3) | in_1) | in_3));
    assign sig_1 = (~((in_2 ^ ((~(in_1 | (~(in_4 & in_3)))) & in_2)) & in_2));
    assign sig_2 = (~((~(in_2 | (~(sig_0 ^ (~in_0))))) | in_3));
    assign sig_3 = (in_0 & ((~((~((~(in_2 ^ in_0)) | sig_2)) | in_1)) & sig_0));
    assign sig_4 = (~(in_0 ^ (in_3 ^ (~(sig_0 & (~(in_2 & sig_3)))))));
    assign sig_5 = (~(in_2 & (~(~(((in_4 ^ sig_2) & sig_4) & sig_2)))));
    assign out_0 = (sig_3 | (~(in_4 | sig_5)));
    assign out_1 = ((~(sig_0 & (~(sig_2 & sig_2)))) & sig_1);
    assign out_2 = (sig_1 | sig_5);
    assign out_3 = (~(sig_4 & ((~sig_0) ^ in_4)));
endmodule
