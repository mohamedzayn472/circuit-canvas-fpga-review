module rtl_module_275 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire [3:0] in_2,
    input wire [3:0] in_3,
    input wire [3:0] in_4,
    input wire [3:0] in_5,
    input wire [3:0] in_6,
    input wire [3:0] in_7,
    output wire [3:0] out_0,
    output wire [3:0] out_1,
    output wire [3:0] out_2,
    output wire [3:0] out_3
);

    wire [3:0] sig_0;
    wire [3:0] sig_1;
    wire [3:0] sig_2;

    assign sig_0 = (~(in_2 | (~(~(~in_6)))));
    assign sig_1 = (~((~(~((in_2 ^ sig_0) & in_2))) & in_7));
    assign sig_2 = (~(~((~((~in_1) & in_5)) & in_7)));
    assign out_0 = (sig_2 & in_6);
    assign out_1 = (~(~sig_1));
    assign out_2 = (~((sig_1 ^ sig_1) | sig_2));
    assign out_3 = (sig_1 & sig_2);
endmodule
