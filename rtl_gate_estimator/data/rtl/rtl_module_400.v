module rtl_module_400 (
    input wire [4-1:0] in_0,
    input wire [4-1:0] in_1,
    input wire [4-1:0] in_2,
    output wire [4-1:0] out_0
);

    wire [4-1:0] tmp_0;

    assign tmp_0 = in_1 - in_2;
    assign out_0 = tmp_0 + in_0;
endmodule
