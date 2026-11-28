module rtl_module_63 (
    input wire [8-1:0] a,
    input wire [8-1:0] b,
    output wire [15:0] p
);
    assign p = a * b;
endmodule
