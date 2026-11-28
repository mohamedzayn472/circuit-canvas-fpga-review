module rtl_module_434 (
    input wire clk,
    input wire we,
    input wire [1:0] addr,
    input wire [3:0] din,
    output reg [3:0] dout
);
    reg [3:0] mem [0:3];
    always @(posedge clk) begin
        if (we) mem[addr] <= din;
        dout <= mem[addr];
    end
endmodule
