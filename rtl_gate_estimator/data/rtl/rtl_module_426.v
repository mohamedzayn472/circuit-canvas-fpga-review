module rtl_module_426 (
    input wire [1:0] in_0,
    input wire [1:0] in_1,
    input wire [1:0] in_2,
    input wire [1:0] in_3,
    output wire [1:0] out_0
);
    wire [1:0] w_0;
    wire [1:0] w_1;
    wire [1:0] w_2;
    assign w_0 = (~in_3);
    assign w_1 = (in_1 | w_0);
    assign w_2 = (in_0 | w_1);
    assign out_0 = (~(in_2 | in_3));
endmodule
