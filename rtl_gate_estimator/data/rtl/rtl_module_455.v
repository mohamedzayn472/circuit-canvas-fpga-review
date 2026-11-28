module rtl_module_455 #(parameter WIDTH = 2) (
    input wire [WIDTH-1:0] in_0,
    input wire [WIDTH-1:0] in_1,
    input wire [WIDTH-1:0] in_2,
    input wire [WIDTH-1:0] in_3,
    output wire [WIDTH-1:0] out_0
);

    wire [WIDTH-1:0] tmp_0;
    wire [WIDTH-1:0] tmp_1;

    assign tmp_0 = in_1 - in_3;
    assign tmp_1 = in_3 - in_0;
    assign out_0 = tmp_1 - in_0;
endmodule
