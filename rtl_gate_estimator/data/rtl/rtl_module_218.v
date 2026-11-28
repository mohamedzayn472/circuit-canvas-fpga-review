module rtl_module_218 (
    input wire [7:0] in_0,
    input wire [7:0] in_1,
    input wire [7:0] in_2,
    output wire [7:0] out_0,
    output wire [7:0] out_1
);

    wire [7:0] sig_0;
    wire [7:0] sig_1;
    wire [7:0] sig_2;

    assign sig_0 = (((in_2 & (~(~(in_0 & in_0)))) & in_0) & in_1);
    assign sig_1 = (~(in_2 | (in_1 & ((in_1 & in_1) & in_2))));
    assign sig_2 = ((sig_1 | (~((~(in_1 | sig_1)) & in_0))) ^ sig_1);
    assign out_0 = (in_2 ^ sig_2);
    assign out_1 = (((~(sig_0 & sig_1)) | in_2) & in_1);
endmodule
