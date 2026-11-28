module rtl_module_100 (
    input wire [1:0] a,
    input wire [1:0] b,
    output wire [1:0] sum,
    output wire [1:0] carry
);
    assign sum = a ^ b;
    assign carry = a & b;
endmodule
