module rtl_module_420 (
    input wire in_0,
    input wire in_1,
    output wire out_0,
    output wire out_1,
    output wire out_2,
    output wire out_3
);

    wire sig_0;
    wire sig_1;

    assign sig_0 = (~(~(in_0 & ((in_1 ^ in_0) ^ in_1))));
    assign sig_1 = (~(~(((~((~(in_1 | in_0)) | in_0)) ^ in_0) & in_0)));
    assign out_0 = (sig_1 & (in_1 & sig_0));
    assign out_1 = (in_0 | (in_1 | in_1));
    assign out_2 = (~in_1);
    assign out_3 = (~(~(sig_0 | sig_0)));
endmodule
