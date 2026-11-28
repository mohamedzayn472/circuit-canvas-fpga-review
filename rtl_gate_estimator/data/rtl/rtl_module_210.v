module rtl_module_210 (
    input wire [8-1:0] in_0,
    input wire [8-1:0] in_1,
    input wire [8-1:0] in_2,
    input wire [8-1:0] in_3,
    output wire [8-1:0] out_0
);

    wire [8-1:0] tmp_0;

    assign tmp_0 = in_2 << 1;
    assign out_0 = tmp_0 + in_0;
endmodule
