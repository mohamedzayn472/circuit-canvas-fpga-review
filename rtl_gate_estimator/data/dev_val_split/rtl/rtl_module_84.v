module rtl_module_84 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    input wire [1:0] in_2,
    input wire [1:0] in_3,
    input wire [1:0] in_4,
    input wire [1:0] in_5,
    input wire [1:0] in_6,
    output wire [1:0] out_0,
    output wire [1:0] out_1
);

    wire [1:0] sig_0;
    wire [1:0] sig_1;

    assign sig_0 = (~(in_2 ^ (in_0 & (~((~((~(in_3 | in_4)) | in_0)) & in_4)))));
    assign sig_1 = (in_4 & (~((~(in_1 | (~(in_6 | in_2)))) & in_3)));
    assign out_0 = (~(sig_0 & sig_1));
    assign out_1 = (~(sig_0 | in_6));
endmodule
