module rtl_module_507 (
    input wire en,
    input wire [3:0] sel,
    output wire [15:0] y
);
    assign y = en ? (16'b1 << sel) : 16'b0;
endmodule
