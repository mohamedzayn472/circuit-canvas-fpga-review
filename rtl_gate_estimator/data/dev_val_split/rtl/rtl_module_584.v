module rtl_module_584 (
    input wire signed [31:0] din,
    input wire [4:0] shamt,
    output wire signed [31:0] dout
);
    assign dout = din >>> shamt;
endmodule
