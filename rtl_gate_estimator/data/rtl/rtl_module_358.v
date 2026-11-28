module rtl_module_358 (
    input wire [15:0] in_0,
    input wire [15:0] in_1,
    output wire [15:0] out_0,
    output wire [15:0] out_1
);
    assign out_0 = {in_0[15:8], in_1[7:0]};
    assign out_1 = {16{1'b1}};
endmodule
