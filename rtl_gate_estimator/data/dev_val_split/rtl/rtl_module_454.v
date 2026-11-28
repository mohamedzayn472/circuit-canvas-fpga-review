module rtl_module_454 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    input wire [1:0] in_2,
    input wire [1:0] in_3,
    output wire [1:0] out_0
);

    wire [1:0] sig_0;
    wire [1:0] sig_1;
    wire [1:0] sig_2;
    wire [1:0] sig_3;
    wire [1:0] sig_4;
    wire [1:0] sig_5;
    wire [1:0] sig_6;
    wire [1:0] sig_7;
    wire [1:0] sig_8;
    wire [1:0] sig_9;
    wire [1:0] sig_10;
    wire [1:0] sig_11;
    wire [1:0] sig_12;

    assign sig_0 = (~(in_1 | (in_0 | (~(in_3 & (~(in_0 & in_1)))))));
    assign sig_1 = (~(in_3 | (~((~(((~(sig_0 ^ in_0)) | in_3) & in_3)) | in_1))));
    assign sig_2 = ((~sig_1) ^ in_1);
    assign sig_3 = (in_1 & (~(sig_1 | ((~(in_2 & sig_1)) ^ sig_0))));
    assign sig_4 = (~((~(sig_0 ^ sig_1)) | sig_2));
    assign sig_5 = (~(in_2 | (~(in_3 & (in_2 ^ ((~(in_1 & (in_1 & sig_1))) & sig_4))))));
    assign sig_6 = (~((~in_1) | sig_1));
    assign sig_7 = (~((~((~((~(~sig_2)) | sig_3)) | sig_1)) & sig_0));
    assign sig_8 = (~(in_1 ^ (~((sig_6 | (sig_2 ^ in_3)) & sig_1))));
    assign sig_9 = (~((in_0 & sig_4) & in_1));
    assign sig_10 = ((((~((sig_5 & sig_8) ^ sig_9)) ^ in_2) & sig_5) & sig_4);
    assign sig_11 = ((~(sig_10 | (sig_3 | (~(sig_1 & sig_5))))) & sig_4);
    assign sig_12 = (~(sig_0 & (~((sig_1 & (~(sig_1 & (sig_5 & sig_5)))) & sig_11))));
    assign out_0 = (~(~(sig_6 | sig_11)));
endmodule
