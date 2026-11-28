module rtl_module_208 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    input wire [1:0] in_2,
    input wire [1:0] in_3,
    input wire [1:0] in_4,
    input wire [1:0] in_5,
    input wire [1:0] in_6,
    input wire [1:0] in_7,
    output wire [1:0] out_0,
    output wire [1:0] out_1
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

    assign sig_0 = ((((in_7 | in_7) & in_0) | in_5) & in_6);
    assign sig_1 = (~((in_7 & (~(in_1 | (in_7 & (~(in_2 & in_2)))))) & in_5));
    assign sig_2 = (~((((((in_3 | in_1) ^ in_3) & in_3) | sig_1) ^ in_6) | sig_1));
    assign sig_3 = ((in_0 | (~(~((in_5 | sig_2) | in_3)))) ^ in_0);
    assign sig_4 = (~(~in_6));
    assign sig_5 = (in_2 ^ (sig_2 | (in_2 ^ sig_1)));
    assign sig_6 = ((in_6 & (~(~((~(in_7 | sig_1)) & in_4)))) | in_3);
    assign sig_7 = (~(((~(in_7 & ((~(sig_6 & in_0)) | in_0))) | sig_0) & sig_0));
    assign sig_8 = (~((in_7 & (~(~((sig_5 & in_0) | in_4)))) | in_2));
    assign out_0 = (sig_5 ^ (in_6 | (~(sig_7 | sig_5))));
    assign out_1 = (~(in_6 | (sig_5 ^ sig_8)));
endmodule
