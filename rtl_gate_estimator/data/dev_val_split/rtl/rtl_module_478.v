module rtl_module_478 (
    input wire [6-1:0] a,
    input wire [6-1:0] b,
    input wire [11:0] c,
    output wire [11:0] p
);
    assign p = (a * b) + c;
endmodule
