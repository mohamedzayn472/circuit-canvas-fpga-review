module rtl_module_474 (
    input wire signed [6-1:0] a,
    input wire signed [6-1:0] b,
    input wire signed [11:0] c,
    output wire signed [11:0] p
);
    assign p = (a * b) + c;
endmodule
