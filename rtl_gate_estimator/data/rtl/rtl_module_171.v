module rtl_module_171 (
    input wire [3:0] a,
    input wire [3:0] b,
    output wire [3:0] sum,
    output wire [3:0] carry
);
    assign sum = a ^ b;
    assign carry = a & b;
endmodule
