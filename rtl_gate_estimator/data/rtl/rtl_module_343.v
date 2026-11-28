module rtl_module_343 (
    input wire clk,
    input wire rst,
    input wire en,
    output reg [15:0] count
);
    always @(posedge clk) begin
        if (rst) count <= 16'b0;
        else if (en) count <= count + 16'd1;
    end
endmodule
