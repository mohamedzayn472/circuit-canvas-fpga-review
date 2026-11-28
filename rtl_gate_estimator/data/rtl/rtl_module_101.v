module rtl_module_101 #(parameter WIDTH = 10) (
    input wire [WIDTH-1:0] a,
    input wire [WIDTH-1:0] b,
    output wire [2*WIDTH-1:0] p
);
    assign p = a * b;
endmodule
