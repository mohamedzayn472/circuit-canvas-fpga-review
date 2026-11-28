module rtl_module_213 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire [3:0] in_2,
    input wire [3:0] in_3,
    input wire [3:0] in_4,
    output wire [3:0] out_0
);

    wire [3:0] sig_0;
    wire [3:0] sig_1;
    wire [3:0] sig_2;
    wire [3:0] sig_3;
    wire [3:0] sig_4;
    wire [3:0] sig_5;
    wire [3:0] sig_6;
    wire [3:0] sig_7;
    wire [3:0] sig_8;

    assign sig_0 = (~(((~(in_2 | (~(in_3 | (in_1 & in_3))))) ^ in_0) & in_2));
    assign sig_1 = (~(in_3 | (in_4 | sig_0)));
    assign sig_2 = ((~((~(~(~(sig_0 | in_0)))) ^ in_0)) | sig_1);
    assign sig_3 = (~(((~(~(in_2 & ((~(sig_2 | sig_0)) ^ sig_2)))) ^ in_4) | in_4));
    assign sig_4 = (in_2 ^ ((in_2 | (sig_2 ^ in_4)) & in_4));
    assign sig_5 = (~(sig_2 | ((in_0 | (in_3 | ((sig_0 & sig_4) & in_4))) | sig_0)));
    assign sig_6 = (~((in_2 ^ (sig_1 & in_0)) & sig_0));
    assign sig_7 = (~((~(in_1 & ((~(sig_4 | (~(sig_4 | (in_4 ^ sig_2))))) ^ sig_2))) & in_0));
    assign sig_8 = ((in_3 ^ (in_3 & (~(~(in_0 & (sig_2 | sig_0)))))) & sig_7);
    assign out_0 = (sig_5 & sig_6);
endmodule
