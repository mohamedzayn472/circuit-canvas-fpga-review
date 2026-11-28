module rtl_module_480 (
    input wire [31:0] din,
    input wire [4:0] shamt,
    input wire dir_r,
    output wire [31:0] dout
);
    assign dout = dir_r ? (din >> shamt) : (din << shamt);
endmodule
