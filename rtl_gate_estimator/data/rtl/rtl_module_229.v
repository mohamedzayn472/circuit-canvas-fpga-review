module rtl_module_229 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    input wire in_3,
    input wire in_4,
    input wire in_5,
    input wire in_6,
    output wire out_0,
    output wire out_1,
    output wire out_2,
    output wire out_3
);

    wire sig_0;
    wire sig_1;
    wire sig_2;

    assign sig_0 = (((~(in_3 | (~(~(in_1 | in_5))))) ^ in_2) | in_4);
    assign sig_1 = (in_6 | (~((~(in_0 & in_0)) ^ in_6)));
    assign sig_2 = (~((sig_0 & (~(in_2 & in_4))) & sig_0));
    assign out_0 = (~((~(sig_1 & in_6)) | sig_0));
    assign out_1 = (~sig_0);
    assign out_2 = (sig_0 ^ (~(sig_2 ^ sig_0)));
    assign out_3 = ((in_6 ^ sig_1) | sig_1);
endmodule
