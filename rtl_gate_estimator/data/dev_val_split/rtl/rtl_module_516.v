module rtl_module_516 (
    input wire signed [7:0] din,
    input wire [2:0] shamt,
    output wire signed [7:0] dout
);
    assign dout = din >>> shamt;
endmodule
