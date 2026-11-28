module rtl_module_19 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire [3:0] in_2,
    output wire [3:0] out_0,
    output wire [3:0] out_1
);
    assign out_0 = {in_0[3:2], in_1[1:0]};
    assign out_1 = in_1;
endmodule
