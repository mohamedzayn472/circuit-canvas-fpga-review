module rtl_module_442 (
    input wire clk,
    input wire we,
    input wire [4:0] addr,
    input wire [15:0] din,
    output reg [15:0] dout
);
    reg [15:0] mem [0:31];
    always @(posedge clk) begin
        if (we) mem[addr] <= din;
        dout <= mem[addr];
    end
endmodule
