module rtl_module_380 (
    input wire clk,
    input wire rst,
    input wire en,
    output reg [7:0] count
);
    always @(posedge clk) begin
        if (rst) count <= 8'b0;
        else if (en) count <= count + 8'd1;
    end
endmodule
