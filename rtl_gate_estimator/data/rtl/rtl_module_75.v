module rtl_module_75 (
    input wire [3:0] in_0,
    input wire [3:0] in_1,
    output wire [3:0] out_0
);
    wire [3:0] w_0;
    wire [3:0] w_1;
    wire [3:0] w_2;
    assign w_0 = (in_0 & in_1);
    assign w_1 = (~((~in_0) & in_0));
    assign w_2 = (in_1 ^ in_0);
    assign out_0 = (~(w_2 | w_1));
endmodule
