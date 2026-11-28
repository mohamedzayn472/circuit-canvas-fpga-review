module rtl_module_274 (
    input wire signed [8-1:0] a,
    input wire signed [8-1:0] b,
    output wire signed [15:0] p
);
    assign p = a * b;
endmodule
