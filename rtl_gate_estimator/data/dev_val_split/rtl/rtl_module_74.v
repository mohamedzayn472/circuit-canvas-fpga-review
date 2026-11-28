module rtl_module_74 (
    input wire [4-1:0] in_0,
    input wire [4-1:0] in_1,
    input wire [4-1:0] in_2,
    input wire [4-1:0] in_3,
    output wire [4-1:0] out_0,
    output wire [4-1:0] out_1
);

    wire [4-1:0] tmp_0;
    wire [4-1:0] tmp_1;

    assign tmp_0 = (in_3 < in_1) ? in_3 : in_1;
    assign tmp_1 = tmp_0 + in_1;
    assign out_0 = tmp_1 ^ in_0;
    assign out_1 = tmp_0 - in_1;
endmodule
