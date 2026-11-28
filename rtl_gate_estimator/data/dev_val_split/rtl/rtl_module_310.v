module rtl_module_310 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    input wire [3:0] in_2,
    output wire [3:0] out_0,
    output wire [3:0] out_1,
    output wire [3:0] out_2
);
    assign out_0 = {4{1'b1}};
    assign out_1 = {4{1'b1}};
    assign out_2 = in_2;
endmodule
