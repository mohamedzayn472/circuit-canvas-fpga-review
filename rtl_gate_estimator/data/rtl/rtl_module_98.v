module rtl_module_98 (
    input wire [12-1:0] a,
    input wire [12-1:0] b,
    output wire [23:0] p
);
    assign p = a * b;
endmodule
