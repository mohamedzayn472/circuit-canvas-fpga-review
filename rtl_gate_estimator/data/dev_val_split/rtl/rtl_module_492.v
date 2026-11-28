module rtl_module_492 (
    input wire [7:0] din,
    input wire [2:0] shamt,
    input wire dir_r,
    output wire [7:0] dout
);
    assign dout = dir_r ? (din >> shamt) : (din << shamt);
endmodule
