module rtl_module_520 (
    input wire [31:0] din,
    input wire [4:0] shamt,
    output wire [31:0] dout
);
    assign dout = din << shamt;
endmodule
