module rtl_module_526 (
    input wire [3:0] din,
    input wire [1:0] shamt,
    output wire [3:0] dout
);
    assign dout = din << shamt;
endmodule
