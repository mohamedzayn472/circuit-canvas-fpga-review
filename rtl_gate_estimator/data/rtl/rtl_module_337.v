module rtl_module_337 (
    input wire [7:0] in_0,
    input wire [7:0] in_1,
    input wire [7:0] in_2,
    input wire [7:0] in_3,
    input wire [7:0] in_4,
    input wire [7:0] in_5,
    input wire [7:0] in_6,
    input wire [7:0] in_7,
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

    assign sig_0 = ((in_4 | in_4) ^ in_4);
    assign sig_1 = (~(~((sig_0 | (in_5 & (~(in_0 & in_0)))) | in_5)));
    assign sig_2 = (~((~(in_6 & (~((~(in_0 & in_6)) | sig_1)))) | in_2));
    assign sig_3 = (~(in_6 & (sig_2 | (~(in_2 | in_1)))));
    assign sig_4 = (in_0 ^ (~(in_1 & (sig_3 | ((sig_2 | (in_1 & in_0)) ^ in_2)))));
    assign sig_5 = (~(~(sig_2 | (~(sig_4 | in_5)))));
    assign sig_6 = (in_2 | (~(((~(sig_4 | sig_4)) | sig_4) & in_0)));
    assign sig_7 = (~((in_5 & ((~(~((in_1 & in_2) & sig_6))) & in_1)) & in_3));
    assign out_0 = (sig_5 & (~in_7));
    assign out_1 = (sig_4 | sig_4);
    assign out_2 = (~(sig_7 | (in_6 | sig_2)));
    assign out_3 = (sig_3 & sig_3);
endmodule
