module rtl_module_167 (
    input wire clk,
    input wire rst,
    input wire we,
    input wire [4:0] addr,
    input wire [7:0] din,
    output reg [7:0] dout
);
    reg [7:0] mem [0:23];
    always @(posedge clk) begin
        if (rst) begin
            dout <= 8'b0;
        end else begin
            if (we) mem[addr] <= din;
            dout <= mem[addr];
        end
    end
endmodule
