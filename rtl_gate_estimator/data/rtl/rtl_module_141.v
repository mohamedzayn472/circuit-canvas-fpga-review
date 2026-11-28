module rtl_module_141 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    input wire [1:0] in_2,
    output wire [1:0] out_0
);
    wire [1:0] w_0;
    wire [1:0] w_1;
    wire [1:0] w_2;
    assign w_0 = (~(in_1 | (~(in_1 | in_2))));
    assign w_1 = (w_0 & in_1);
    assign w_2 = (in_1 | in_2);
    assign out_0 = (~(in_1 | in_2));
endmodule
