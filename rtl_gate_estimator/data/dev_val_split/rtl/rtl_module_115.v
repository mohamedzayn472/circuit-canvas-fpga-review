module rtl_module_115 #(parameter WIDTH = 10) (
    input wire signed [WIDTH-1:0] a,
    input wire signed [WIDTH-1:0] b,
    input wire signed [2*WIDTH-1:0] c,
    output wire signed [2*WIDTH-1:0] p
);
    assign p = (a * b) + c;
endmodule
