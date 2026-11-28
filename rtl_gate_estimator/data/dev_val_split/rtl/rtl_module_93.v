module rtl_module_93 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    input wire in_3,
    input wire in_4,
    input wire in_5,
    input wire in_6,
    input wire in_7,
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

    assign sig_0 = (in_2 | (~(in_6 & (~(in_1 & (in_4 | (~((~(in_7 & in_0)) | in_3))))))));
    assign sig_1 = (sig_0 ^ (~(in_7 | (in_6 | in_6))));
    assign sig_2 = (~((~(~((in_3 & ((~(sig_1 | sig_0)) ^ in_1)) & in_5))) | sig_1));
    assign sig_3 = (~((~(sig_0 | (~(sig_0 ^ (~(in_0 & in_1)))))) | sig_1));
    assign sig_4 = (~(~(~((~(sig_3 & sig_0)) | in_0))));
    assign sig_5 = (~((in_7 & (~(in_2 | in_5))) & sig_0));
    assign sig_6 = (in_0 & (~(~(sig_4 | (~((~in_5) | in_1))))));
    assign out_0 = (sig_4 & (~((sig_1 | sig_6) | sig_0)));
    assign out_1 = (~sig_0);
    assign out_2 = (~(sig_4 | sig_4));
    assign out_3 = ((~(~(sig_4 & sig_4))) | sig_1);
endmodule
