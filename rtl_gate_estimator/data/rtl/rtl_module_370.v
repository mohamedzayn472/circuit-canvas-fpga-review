module rtl_module_370 (
    input wire clk,
    input wire rst,
    input wire we,
    input wire [4:0] addr,
    input wire [3:0] din,
    output reg [3:0] dout
);
    reg [3:0] mem [0:31];
    always @(posedge clk) begin
        if (rst) begin
            dout <= 4'b0;
        end else begin
            if (we) mem[addr] <= din;
            dout <= mem[addr];
        end
    end
endmodule
