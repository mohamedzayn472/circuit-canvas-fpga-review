module rtl_module_407 (
    input wire signed [3-1:0] a,
    input wire signed [3-1:0] b,
    output wire signed [5:0] p
);
    assign p = a * b;
endmodule
