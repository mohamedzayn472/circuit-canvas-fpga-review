module rtl_module_538 (
    input wire [3:0] din,
    input wire [1:0] shamt,
    input wire dir_r,
    output wire [3:0] dout
);
    assign dout = dir_r ? (din >> shamt) : (din << shamt);
endmodule
