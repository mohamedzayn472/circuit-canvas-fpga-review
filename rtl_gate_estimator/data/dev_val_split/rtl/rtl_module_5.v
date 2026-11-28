module rtl_module_5 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire [3:0] in_2,
    input wire [3:0] in_3,
    input wire [3:0] in_4,
    input wire [3:0] in_5,
    input wire [3:0] in_6,
    output wire [3:0] out_0,
    output wire [3:0] out_1
);

    wire [3:0] sig_0;
    wire [3:0] sig_1;
    wire [3:0] sig_2;
    wire [3:0] sig_3;

    assign sig_0 = (in_0 | (~(in_4 & (~((in_6 & (~(in_2 & (in_3 ^ in_0)))) & in_1)))));
    assign sig_1 = ((~(in_6 & (in_3 | (in_6 | (~(in_4 | (~in_2))))))) & in_5);
    assign sig_2 = (~(in_1 & (in_0 | (((in_0 ^ sig_1) & in_3) | in_0))));
    assign sig_3 = (~((~(in_3 | (~(sig_2 & in_2)))) | in_6));
    assign out_0 = (~(sig_1 | sig_0));
    assign out_1 = (~((sig_3 & sig_3) | in_5));
endmodule
