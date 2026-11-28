module rtl_module_11 (
    input wire [3-1:0] a,
    input wire [3-1:0] b,
    output wire [5:0] p
);
    assign p = a * b;
endmodule
