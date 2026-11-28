module rtl_module_368 (
    input wire clk,
    input wire rst,
    input wire din,
    output reg [3:0] q
);
    always @(posedge clk) begin
        if (rst) q <= 4'b0;
        else q <= {q[2:0], din};
    end
endmodule
