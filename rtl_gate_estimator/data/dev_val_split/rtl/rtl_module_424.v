module rtl_module_424 (
    input wire clk,
    input wire rst,
    input wire we,
    input wire [4:0] addr,
    input wire [15:0] din,
    output reg [15:0] dout
);
    reg [15:0] mem [0:23];
    always @(posedge clk) begin
        if (rst) begin
            dout <= 16'b0;
        end else begin
            if (we) mem[addr] <= din;
            dout <= mem[addr];
        end
    end
endmodule
