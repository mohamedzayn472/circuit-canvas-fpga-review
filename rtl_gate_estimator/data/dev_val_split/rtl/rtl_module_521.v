module rtl_module_521 (
    input wire en,
    input wire [2:0] sel,
    output wire [7:0] y
);
    assign y = en ? (8'b1 << sel) : 8'b0;
endmodule
