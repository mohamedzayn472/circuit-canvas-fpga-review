module rtl_module_311 (
    input wire clk,
    input wire we,
    input wire [4:0] addr,
    input wire [11:0] din,
    output reg [11:0] dout
);
    reg [11:0] mem [0:23];
    always @(posedge clk) begin
        if (we) mem[addr] <= din;
        dout <= mem[addr];
    end
endmodule
