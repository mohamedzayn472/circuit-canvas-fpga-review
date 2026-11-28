module rtl_module_435 (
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
    output wire [7:0] out_2
);

    wire [7:0] sig_0;
    wire [7:0] sig_1;
    wire [7:0] sig_2;
    wire [7:0] sig_3;
    wire [7:0] sig_4;
    wire [7:0] sig_5;

    assign sig_0 = (~(in_5 & (in_3 & (~(in_3 & (in_2 | (~in_3)))))));
    assign sig_1 = (in_2 | (~(in_3 & (~(in_2 & (~(((~(in_5 & sig_0)) & sig_0) & in_2)))))));
    assign sig_2 = (~((in_2 ^ ((~(sig_0 ^ in_6)) & in_7)) | in_4));
    assign sig_3 = (~(in_7 | (~((~((sig_1 ^ in_3) | in_1)) & in_6))));
    assign sig_4 = ((~((~((~(~sig_1)) | in_3)) | in_5)) | in_4);
    assign sig_5 = ((~(in_1 | (~((~((~(in_2 | in_3)) & sig_2)) | in_5)))) & sig_0);
    assign out_0 = (~((~(sig_2 | sig_5)) & sig_5));
    assign out_1 = (sig_0 ^ ((sig_4 & sig_2) ^ sig_5));
    assign out_2 = (~((in_7 | in_7) ^ sig_3));
endmodule
