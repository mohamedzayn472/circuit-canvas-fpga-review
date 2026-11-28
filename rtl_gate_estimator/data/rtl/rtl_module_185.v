module rtl_module_185 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    input wire [1:0] in_2,
    input wire [1:0] in_3,
    input wire [1:0] in_4,
    input wire [1:0] in_5,
    output wire [1:0] out_0,
    output wire [1:0] out_1
);

    wire [1:0] sig_0;
    wire [1:0] sig_1;
    wire [1:0] sig_2;
    wire [1:0] sig_3;
    wire [1:0] sig_4;

    assign sig_0 = (~(in_4 & (~((in_4 | (in_1 | (in_3 ^ (~(in_4 | in_5))))) | in_2))));
    assign sig_1 = ((in_1 ^ sig_0) | sig_0);
    assign sig_2 = (~(in_0 ^ (~(~((~(in_2 | in_4)) | in_1)))));
    assign sig_3 = (~(((~(sig_1 & (~((~((in_3 | in_3) & in_5)) & sig_1)))) ^ in_5) & sig_0));
    assign sig_4 = ((in_0 | (sig_0 | in_0)) | sig_0);
    assign out_0 = ((sig_1 | (sig_1 & in_5)) | sig_4);
    assign out_1 = (~sig_1);
endmodule
