module rtl_module_134 #(parameter WIDTH = 2) (
    input wire [WIDTH-1:0] in_0,
    input wire [WIDTH-1:0] in_1,
    output wire [WIDTH-1:0] out_0
);

    wire [WIDTH-1:0] tmp_0;

    assign tmp_0 = in_1 - in_0;
    assign out_0 = tmp_0 - in_0;
endmodule
