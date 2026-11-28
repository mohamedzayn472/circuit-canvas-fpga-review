module rtl_module_160 (
    input wire [4-1:0] a,
    input wire [4-1:0] b,
    output wire [7:0] p
);
    assign p = a * b;
endmodule
