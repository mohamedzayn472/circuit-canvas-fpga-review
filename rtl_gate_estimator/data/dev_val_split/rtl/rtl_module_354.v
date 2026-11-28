module rtl_module_354 (
    input wire signed [12-1:0] a,
    input wire signed [12-1:0] b,
    input wire signed [23:0] c,
    output wire signed [23:0] p
);
    assign p = (a * b) + c;
endmodule
