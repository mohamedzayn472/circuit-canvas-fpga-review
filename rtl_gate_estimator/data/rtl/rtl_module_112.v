module rtl_module_112 (
    input wire [15:0] in_0,
    output wire [15:0] out_0
);
    assign out_0 = {in_0[15:8], in_0[7:0]};
endmodule
