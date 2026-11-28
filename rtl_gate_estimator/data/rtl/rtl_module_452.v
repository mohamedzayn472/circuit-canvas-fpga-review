module rtl_module_452 (
    input wire clk,
    input wire rst,
    input wire din,
    output reg [7:0] q
);
    always @(posedge clk) begin
        if (rst) q <= 8'b0;
        else q <= {q[6:0], din};
    end
endmodule
