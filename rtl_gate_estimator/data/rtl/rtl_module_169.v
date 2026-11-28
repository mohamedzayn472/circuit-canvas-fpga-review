module rtl_module_169 (
    input wire signed [16-1:0] a,
    input wire signed [16-1:0] b,
    output wire signed [31:0] p
);
    assign p = a * b;
endmodule
