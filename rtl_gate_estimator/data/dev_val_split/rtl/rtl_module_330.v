module rtl_module_330 (
    input wire signed [12-1:0] a,
    input wire signed [12-1:0] b,
    output wire signed [23:0] p
);
    assign p = a * b;
endmodule
