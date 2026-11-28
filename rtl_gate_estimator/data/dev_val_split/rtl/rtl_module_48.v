module rtl_module_48 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    input wire in_3,
    input wire in_4,
    input wire in_5,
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
    wire sig_6;
    wire sig_7;
    wire sig_8;
    wire sig_9;

    assign sig_0 = (in_5 ^ (~((in_1 ^ (in_0 | (in_0 ^ in_1))) | in_2)));
    assign sig_1 = ((sig_0 | (in_1 ^ in_1)) & in_0);
    assign sig_2 = (~(in_4 | (~(~(~((~((~in_5) & in_5)) & in_1))))));
    assign sig_3 = (sig_2 & ((~(in_1 & (((~sig_1) ^ in_0) & in_4))) ^ sig_2));
    assign sig_4 = ((~(~(in_1 & (~(in_5 | ((sig_1 ^ sig_3) | in_0)))))) & in_2);
    assign sig_5 = (~(~(~(in_0 & (~(in_5 & (~((in_5 | in_5) & sig_0))))))));
    assign sig_6 = ((((sig_3 & (~(sig_4 & (~(sig_0 | in_4))))) ^ in_5) & sig_4) ^ in_5);
    assign sig_7 = (~((~(sig_5 | (~(in_2 | (~(sig_4 & (~(in_4 | in_1)))))))) | sig_2));
    assign sig_8 = (~(~(sig_7 & ((in_3 & ((in_2 ^ in_3) ^ sig_6)) ^ in_2))));
    assign sig_9 = (~((~(sig_6 | (~(sig_5 & ((~((sig_6 ^ sig_8) | sig_3)) & in_2))))) & sig_5));
    assign out_0 = ((~(sig_1 | sig_9)) ^ sig_7);
    assign out_1 = (~(sig_5 | (~(sig_2 & sig_1))));
    assign out_2 = (sig_7 ^ sig_8);
    assign out_3 = ((~sig_6) ^ sig_6);
endmodule
