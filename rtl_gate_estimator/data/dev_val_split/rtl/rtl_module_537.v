module rtl_module_537 (
    input wire clk,
    input wire we,
    input wire [1:0] waddr,
    input wire [1:0] raddr_a,
    input wire [1:0] raddr_b,
    input wire [7:0] wdata,
    output wire [7:0] rdata_a,
    output wire [7:0] rdata_b
);
    reg [7:0] regs [0:3];
    always @(posedge clk) begin
        if (we) regs[waddr] <= wdata;
    end
    assign rdata_a = regs[raddr_a];
    assign rdata_b = regs[raddr_b];
endmodule
