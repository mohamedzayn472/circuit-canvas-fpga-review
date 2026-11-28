module rtl_module_403 (
    input wire clk,
    input wire [3:0] d,
    output reg [3:0] q
);
    always @(posedge clk) q <= d;
endmodule
