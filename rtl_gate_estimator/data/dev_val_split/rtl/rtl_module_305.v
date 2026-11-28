module rtl_module_305 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    output wire [3:0] out_0,
    output wire [3:0] out_1,
    output wire [3:0] out_2
);

    wire [3:0] sig_0;
    wire [3:0] sig_1;
    wire [3:0] sig_2;
    wire [3:0] sig_3;
    wire [3:0] sig_4;
    wire [3:0] sig_5;
    wire [3:0] sig_6;

    assign sig_0 = (in_0 | ((in_1 & in_0) ^ in_0));
    assign sig_1 = ((~(in_1 & sig_0)) | in_1);
    assign sig_2 = (~((~(((~(in_0 & sig_0)) ^ in_1) & sig_1)) | sig_1));
    assign sig_3 = (((~(in_1 | sig_2)) & in_1) ^ sig_0);
    assign sig_4 = (~((sig_2 ^ (~(sig_0 | (sig_1 | (~(sig_1 | (~(sig_1 & sig_3)))))))) | in_1));
    assign sig_5 = (sig_1 & (sig_0 ^ (~(((~(in_0 | in_0)) & in_0) ^ in_0))));
    assign sig_6 = (~(~(sig_0 | sig_5)));
    assign out_0 = (~(in_0 | (~(sig_1 & (~(in_1 | sig_4))))));
    assign out_1 = (~(sig_0 & (~(in_0 | (sig_6 ^ sig_1)))));
    assign out_2 = (((sig_0 & sig_3) | in_0) | sig_4);
endmodule
