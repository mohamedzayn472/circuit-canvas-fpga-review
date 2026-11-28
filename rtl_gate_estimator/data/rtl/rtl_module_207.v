module rtl_module_207 #(parameter WIDTH = 6) (
    input wire signed [WIDTH-1:0] a,
    input wire signed [WIDTH-1:0] b,
    output wire signed [2*WIDTH-1:0] p
);
    assign p = a * b;
endmodule
