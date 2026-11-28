module rtl_module_61 #(parameter WIDTH = 2) (
    input wire [WIDTH-1:0] in_0,
    input wire [WIDTH-1:0] in_1,
    output wire [WIDTH-1:0] out_0
);

    wire [WIDTH-1:0] tmp_0;
    wire [WIDTH-1:0] tmp_1;

    assign tmp_0 = (in_1 < in_0) ? in_1 : in_0;
    assign tmp_1 = tmp_0 << 1;
    assign out_0 = tmp_1 - in_0;
endmodule
