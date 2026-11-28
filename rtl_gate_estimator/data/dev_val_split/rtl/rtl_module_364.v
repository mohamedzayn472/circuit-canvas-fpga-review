module rtl_module_364 (
    input wire [16-1:0] a,
    input wire [16-1:0] b,
    input wire [31:0] c,
    output wire [31:0] p
);
    assign p = (a * b) + c;
endmodule
