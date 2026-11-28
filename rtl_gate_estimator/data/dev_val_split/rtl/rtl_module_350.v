module rtl_module_350 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire [3:0] in_2,
    input wire [3:0] in_3,
    input wire [3:0] in_4,
    input wire [3:0] in_5,
    input wire [3:0] in_6,
    input wire [3:0] in_7,
    output wire [3:0] out_0,
    output wire [3:0] out_1
);

    wire [3:0] sig_0;
    wire [3:0] sig_1;
    wire [3:0] sig_2;

    assign sig_0 = (~(in_7 | ((~in_1) | in_4)));
    assign sig_1 = (~(in_1 | (~(in_6 | (~in_6)))));
    assign sig_2 = (~(in_6 & ((in_2 | (~(in_5 & in_6))) ^ in_3)));
    assign out_0 = (sig_1 ^ (sig_2 & sig_0));
    assign out_1 = (~(in_7 & sig_2));
endmodule
