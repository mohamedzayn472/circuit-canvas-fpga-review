module rtl_module_201 (
    input wire [7:0] in_0,
    output wire [7:0] out_0,
    output wire [7:0] out_1,
    output wire [7:0] out_2
);
    assign out_0 = in_0;
    assign out_1 = in_0;
    assign out_2 = {in_0[7:4], in_0[3:0]};
endmodule
