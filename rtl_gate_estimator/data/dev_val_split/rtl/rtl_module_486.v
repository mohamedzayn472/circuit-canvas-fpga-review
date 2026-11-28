module rtl_module_486 (
    input wire [7:0] din,
    input wire [2:0] shamt,
    output wire [7:0] dout
);
    assign dout = din << shamt;
endmodule
