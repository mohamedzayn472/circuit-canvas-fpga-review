module rtl_module_411 (
    input wire clk,
    input wire [15:0] d,
    output reg [15:0] q
);
    always @(posedge clk) q <= d;
endmodule
