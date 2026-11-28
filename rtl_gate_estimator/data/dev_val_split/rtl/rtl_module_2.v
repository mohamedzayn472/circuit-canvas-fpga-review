module rtl_module_2 (
    input wire [2-1:0] a,
    input wire [2-1:0] b,
    input wire [3:0] c,
    output wire [3:0] p
);
    assign p = (a * b) + c;
endmodule
