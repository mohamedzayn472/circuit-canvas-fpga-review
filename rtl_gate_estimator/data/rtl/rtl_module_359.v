module rtl_module_359 #(parameter WIDTH = 8) (
    input wire [WIDTH-1:0] in_0,
    input wire [WIDTH-1:0] in_1,
    input wire [WIDTH-1:0] in_2,
    input wire [WIDTH-1:0] in_3,
    output wire [WIDTH-1:0] out_0
);

    wire [WIDTH-1:0] tmp_0;

    assign tmp_0 = in_1 * in_2;
    assign out_0 = tmp_0 + in_0;
endmodule
