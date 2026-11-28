module rtl_module_300 (
    input wire signed [10-1:0] a,
    input wire signed [10-1:0] b,
    output wire signed [19:0] p
);
    assign p = a * b;
endmodule
