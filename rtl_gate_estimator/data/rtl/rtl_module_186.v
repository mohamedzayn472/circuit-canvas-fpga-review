module rtl_module_186 (
    input wire clk,
    input wire rst,
    input wire din,
    output reg [15:0] q
);
    always @(posedge clk) begin
        if (rst) q <= 16'b0;
        else q <= {q[14:0], din};
    end
endmodule
