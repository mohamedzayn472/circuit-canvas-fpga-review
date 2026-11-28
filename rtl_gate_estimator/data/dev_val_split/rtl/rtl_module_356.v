module rtl_module_356 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    input wire [1:0] in_2,
    input wire [1:0] in_3,
    input wire [1:0] in_4,
    output wire [1:0] out_0,
    output wire [1:0] out_1,
    output wire [1:0] out_2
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
    wire [1:0] sig_13;

    assign sig_0 = (in_3 & (in_4 & in_1));
    assign sig_1 = ((~(in_3 & (~((~(~sig_0)) & in_1)))) & in_0);
    assign sig_2 = ((sig_1 ^ (sig_0 | ((~(in_1 & in_1)) ^ in_0))) ^ in_4);
    assign sig_3 = ((~(sig_2 | (in_2 | (in_3 & ((in_2 & sig_2) & in_0))))) & in_1);
    assign sig_4 = (sig_3 | (~(~((~(in_3 | ((in_4 | sig_2) ^ sig_3))) | in_4))));
    assign sig_5 = ((~sig_4) ^ sig_2);
    assign sig_6 = ((~(sig_0 & (in_4 | sig_3))) | in_2);
    assign sig_7 = (~((~(~(sig_2 | in_1))) | in_0));
    assign sig_8 = (~(sig_1 ^ ((((~(sig_1 & sig_2)) ^ sig_1) & in_0) & sig_1)));
    assign sig_9 = ((sig_8 & (~(((in_4 & (~(sig_0 & sig_7))) ^ sig_4) & in_0))) ^ sig_8);
    assign sig_10 = (~(in_2 | (sig_7 & (sig_4 & (~((~(~(sig_9 | sig_5))) & sig_3))))));
    assign sig_11 = (~(sig_3 | ((((in_2 ^ sig_3) & sig_4) | sig_7) | sig_3)));
    assign sig_12 = (~((sig_10 & (in_1 & ((~((~(sig_3 | sig_5)) & sig_9)) ^ sig_9))) & sig_1));
    assign sig_13 = (((~((~(((sig_9 & sig_0) ^ sig_3) & sig_10)) & sig_0)) ^ in_1) & in_1);
    assign out_0 = (~(~(sig_6 & (in_4 ^ sig_5))));
    assign out_1 = (~(in_4 | sig_9));
    assign out_2 = ((sig_1 & sig_12) & sig_5);
endmodule
