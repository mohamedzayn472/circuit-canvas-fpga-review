module rtl_module_488 (
    input wire [15:0] din,
    input wire [3:0] shamt,
    output wire [15:0] dout
);
    assign dout = din << shamt;
endmodule
