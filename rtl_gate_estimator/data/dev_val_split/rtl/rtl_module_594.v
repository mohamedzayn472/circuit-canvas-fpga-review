module rtl_module_594 (
    input wire signed [3:0] din,
    input wire [1:0] shamt,
    output wire signed [3:0] dout
);
    assign dout = din >>> shamt;
endmodule
