module rtl_module_377 (
    input wire [7:0] in_0,
    input wire [7:0] in_1,
    input wire [7:0] in_2,
    input wire [7:0] in_3,
    input wire [7:0] in_4,
    output wire [7:0] out_0,
    output wire [7:0] out_1,
    output wire [7:0] out_2
);

    wire [7:0] sig_0;
    wire [7:0] sig_1;

    assign sig_0 = (in_2 ^ (~((in_0 | in_1) ^ in_1)));
    assign sig_1 = ((in_0 & (in_2 ^ (in_2 ^ (in_1 | (in_2 & in_2))))) ^ sig_0);
    assign out_0 = (in_3 | in_4);
    assign out_1 = (~(in_4 & in_3));
    assign out_2 = (sig_0 ^ in_4);
endmodule
