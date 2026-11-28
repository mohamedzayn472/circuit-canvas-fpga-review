module rtl_module_222 (
    input wire [32-1:0] in_0,
    input wire [32-1:0] in_1,
    input wire [32-1:0] in_2,
    output wire [32-1:0] out_0
);

    wire [32-1:0] tmp_0;
    wire [32-1:0] tmp_1;

    assign tmp_0 = in_0 >> 1;
    assign tmp_1 = in_2 - in_1;
    assign out_0 = tmp_1 - in_0;
endmodule
