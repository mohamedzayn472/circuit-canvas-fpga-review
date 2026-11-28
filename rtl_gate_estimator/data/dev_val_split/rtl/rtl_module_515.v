module rtl_module_515 (
    input wire en,
    input wire [1:0] sel,
    output wire [3:0] y
);
    assign y = en ? (4'b1 << sel) : 4'b0;
endmodule
