module rtl_module_414 #(parameter WIDTH = 2) (
    input wire [WIDTH-1:0] a,
    input wire [WIDTH-1:0] b,
    input wire [2*WIDTH-1:0] c,
    output wire [2*WIDTH-1:0] p
);
    assign p = (a * b) + c;
endmodule
