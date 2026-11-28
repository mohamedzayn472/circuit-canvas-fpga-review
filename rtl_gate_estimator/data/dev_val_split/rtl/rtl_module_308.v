module rtl_module_308 (
    input wire in_0,
    input wire in_1,
    input wire in_2,
    input wire in_3,
    output wire out_0,
    output wire out_1,
    output wire out_2
);

    wire sig_0;
    wire sig_1;
    wire sig_2;
    wire sig_3;
    wire sig_4;

    assign sig_0 = (~((~((~(in_0 | ((~(in_3 | in_0)) ^ in_3))) & in_2)) | in_0));
    assign sig_1 = ((~((sig_0 & ((~in_3) & in_1)) ^ in_3)) | in_3);
    assign sig_2 = (~(in_3 | ((in_1 | (~(~(in_2 ^ in_2)))) ^ in_2)));
    assign sig_3 = ((((~(in_2 | (~in_0))) ^ sig_1) | in_1) | in_1);
    assign sig_4 = ((sig_2 & ((~(sig_3 | ((~sig_0) | in_1))) | in_2)) ^ sig_2);
    assign out_0 = (in_3 & in_3);
    assign out_1 = (~(in_2 | in_3));
    assign out_2 = (~(~(sig_3 & in_2)));
endmodule
