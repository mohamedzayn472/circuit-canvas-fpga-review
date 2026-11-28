module rtl_module_398 (
    input wire signed [4-1:0] a,
    input wire signed [4-1:0] b,
    output wire signed [7:0] p
);
    assign p = a * b;
endmodule
