module rtl_module_65 (
    input wire [7:0] in_0,
    input wire [7:0] in_1,
    output wire [7:0] out_0,
    output wire [7:0] out_1,
    output wire [7:0] out_2
);
    assign out_0 = 8'b0;
    assign out_1 = in_1;
    assign out_2 = {in_0[7:4], in_1[3:0]};
endmodule
