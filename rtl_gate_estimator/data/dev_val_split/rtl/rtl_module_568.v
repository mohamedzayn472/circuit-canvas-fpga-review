module rtl_module_568 (
    input wire [15:0] din,
    input wire [3:0] shamt,
    input wire dir_r,
    output wire [15:0] dout
);
    assign dout = dir_r ? (din >> shamt) : (din << shamt);
endmodule
