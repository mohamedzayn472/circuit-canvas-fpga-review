module rtl_module_417 (
    input wire signed [3-1:0] a,
    input wire signed [3-1:0] b,
    input wire signed [5:0] c,
    output wire signed [5:0] p
);
    assign p = (a * b) + c;
endmodule
