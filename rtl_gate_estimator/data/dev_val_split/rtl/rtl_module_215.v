module rtl_module_215 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire [3:0] in_2,
    input wire [3:0] in_3,
    input wire [3:0] in_4,
    input wire [3:0] in_5,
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
    wire [3:0] sig_9;
    wire [3:0] sig_10;
    wire [3:0] sig_11;

    assign sig_0 = (in_3 | (~((~((~in_2) ^ in_0)) | in_2)));
    assign sig_1 = ((~(in_5 | in_3)) | sig_0);
    assign sig_2 = (~((~(~(in_2 | sig_0))) | in_1));
    assign sig_3 = (~(~(((sig_0 & in_1) ^ in_4) & sig_2)));
    assign sig_4 = ((((~(in_4 ^ (~(in_0 & sig_1)))) | in_4) | sig_1) | in_0);
    assign sig_5 = (~((~((~(sig_4 & sig_4)) | sig_0)) | sig_4));
    assign sig_6 = (sig_3 ^ (~in_1));
    assign sig_7 = (~(~((~((~(in_5 | (~(sig_5 | sig_1)))) ^ sig_3)) & in_4)));
    assign sig_8 = ((sig_1 ^ sig_5) | in_2);
    assign sig_9 = (~(~(in_3 | ((in_4 & in_4) ^ sig_8))));
    assign sig_10 = ((~((sig_4 | sig_4) & sig_3)) & sig_5);
    assign sig_11 = ((sig_10 | (sig_0 & (in_4 | (~((sig_5 ^ sig_9) & in_5))))) ^ in_3);
    assign out_0 = (sig_0 & sig_11);
endmodule
