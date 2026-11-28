module rtl_module_120 (
    input wire [3-1:0] a,
    input wire [3-1:0] b,
    input wire [5:0] c,
    output wire [5:0] p
);
    assign p = (a * b) + c;
endmodule
