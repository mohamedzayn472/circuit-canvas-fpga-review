module rtl_module_270 (
    input wire [7:0] in_0,
    input wire [7:0] in_1,
    input wire [7:0] in_2,
    input wire [7:0] in_3,
    input wire [7:0] in_4,
    input wire [7:0] in_5,
    input wire [7:0] in_6,
    output wire [7:0] out_0,
    output wire [7:0] out_1,
    output wire [7:0] out_2,
    output wire [7:0] out_3
);

    wire [7:0] sig_0;
    wire [7:0] sig_1;
    wire [7:0] sig_2;
    wire [7:0] sig_3;
    wire [7:0] sig_4;
    wire [7:0] sig_5;
    wire [7:0] sig_6;
    wire [7:0] sig_7;
    wire [7:0] sig_8;
    wire [7:0] sig_9;
    wire [7:0] sig_10;
    wire [7:0] sig_11;
    wire [7:0] sig_12;

    assign sig_0 = (~((in_0 ^ (~((~(in_6 & ((~(in_2 & in_3)) ^ in_0))) & in_3))) | in_5));
    assign sig_1 = (((~(~(((~(in_6 | in_3)) ^ in_0) | in_1))) | in_1) | sig_0);
    assign sig_2 = (in_0 ^ (in_4 & ((((in_3 ^ in_2) | in_2) | sig_1) & in_3)));
    assign sig_3 = (~(~((in_5 & in_3) | in_3)));
    assign sig_4 = (~((in_3 | (~(in_2 & (~(in_6 & in_1))))) | in_5));
    assign sig_5 = (~(sig_1 | (in_4 | (in_0 & (~((~(in_3 & sig_1)) & in_2))))));
    assign sig_6 = ((~(sig_3 | (in_6 & (~(~(sig_2 | in_1)))))) | in_5);
    assign sig_7 = ((sig_5 ^ (~(((~(sig_0 & sig_4)) ^ sig_0) | sig_2))) | in_0);
    assign sig_8 = (~((~in_3) | in_4));
    assign sig_9 = (~(((((~(in_4 & in_2)) ^ sig_2) ^ sig_4) | in_1) & sig_3));
    assign sig_10 = (~(~((~(sig_1 ^ sig_5)) ^ sig_7)));
    assign sig_11 = ((in_6 ^ (((~((~(in_2 & sig_10)) & sig_0)) ^ in_2) & sig_10)) & sig_1);
    assign sig_12 = (~((sig_11 ^ (sig_5 | (~(sig_4 | (~((sig_10 | sig_1) & sig_2)))))) | in_0));
    assign out_0 = ((~(sig_9 | sig_1)) | sig_5);
    assign out_1 = (~((~(~(sig_11 | sig_5))) & in_6));
    assign out_2 = (~sig_10);
    assign out_3 = (~(sig_11 | (~sig_5)));
endmodule
