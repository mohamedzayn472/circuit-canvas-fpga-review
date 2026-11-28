module rtl_module_138 (
    input wire clk,
    input wire we,
    input wire [2:0] addr,
    input wire [7:0] din,
    output reg [7:0] dout
);
    reg [7:0] mem [0:7];
    always @(posedge clk) begin
        if (we) mem[addr] <= din;
        dout <= mem[addr];
    end
endmodule
