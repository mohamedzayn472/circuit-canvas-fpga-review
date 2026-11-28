module rtl_module_29 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire [3:0] in_2,
    input wire [3:0] in_3,
    output wire [3:0] out_0
);
    wire [3:0] w_0;
    assign w_0 = (~((in_3 | in_1) & in_3));
    assign out_0 = (in_2 & in_3);
endmodule
