module rtl_module_500 (
    input wire signed [15:0] din,
    input wire [3:0] shamt,
    output wire signed [15:0] dout
);
    assign dout = din >>> shamt;
endmodule
