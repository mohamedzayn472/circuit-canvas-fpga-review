module rtl_module_7 (
    input wire [32-1:0] in_0,
    input wire [32-1:0] in_1,
    output wire [32-1:0] out_0
);

    wire [32-1:0] tmp_0;
    wire [32-1:0] tmp_1;
    wire [32-1:0] tmp_2;

    assign tmp_0 = in_0 + in_1;
    assign tmp_1 = in_1 - tmp_0;
    assign tmp_2 = in_1 >> 1;
    assign out_0 = tmp_2 + in_0;
endmodule
