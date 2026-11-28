module rtl_module_333 (
    input wire [16-1:0] a,
    input wire [16-1:0] b,
    output wire [31:0] p
);
    assign p = a * b;
endmodule
