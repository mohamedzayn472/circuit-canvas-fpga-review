module rtl_module_254 (
    input wire clk,
    input wire rst,
    input wire we,
    input wire [3:0] addr,
    input wire [11:0] din,
    output reg [11:0] dout
);
    reg [11:0] mem [0:11];
    always @(posedge clk) begin
        if (rst) begin
            dout <= 12'b0;
        end else begin
            if (we) mem[addr] <= din;
            dout <= mem[addr];
        end
    end
endmodule
