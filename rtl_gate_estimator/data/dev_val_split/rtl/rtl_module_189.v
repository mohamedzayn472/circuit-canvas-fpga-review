module rtl_module_189 (
    input wire [7:0] in_0,
    input wire [7:0] in_1,
    input wire [7:0] in_2,
    output wire [7:0] out_0,
    output wire [7:0] out_1,
    output wire [7:0] out_2
);
    assign out_0 = 8'b0;
    assign out_1 = {in_1[7:4], in_2[3:0]};
    assign out_2 = in_2;
endmodule
