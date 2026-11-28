module rtl_module_425 (
    input wire signed [2-1:0] a,
    input wire signed [2-1:0] b,
    output wire signed [3:0] p
);
    assign p = a * b;
endmodule
