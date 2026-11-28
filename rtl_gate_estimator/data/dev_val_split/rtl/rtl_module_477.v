module rtl_module_477 (
    input wire [7:0] in_0,
    input wire [7:0] in_1,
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
    wire [7:0] sig_6;

    assign sig_0 = ((in_0 ^ (in_0 ^ (~((~(in_0 & in_0)) ^ in_0)))) | in_1);
    assign sig_1 = (~(~(in_1 | ((in_0 ^ (in_0 ^ in_0)) & in_1))));
    assign sig_2 = (~(~(sig_1 | (~in_1))));
    assign sig_3 = (in_1 ^ (~sig_0));
    assign sig_4 = (in_0 ^ ((~((sig_0 | (in_0 ^ in_0)) & sig_0)) | sig_3));
    assign sig_5 = ((~(sig_3 | ((~(sig_4 & (sig_3 & sig_0))) ^ sig_2))) ^ sig_1);
    assign sig_6 = ((sig_0 | in_1) | sig_1);
    assign out_0 = ((in_1 ^ sig_4) ^ in_1);
    assign out_1 = (in_1 & (~(sig_0 & (~sig_4))));
    assign out_2 = ((sig_2 & sig_1) | sig_6);
endmodule
