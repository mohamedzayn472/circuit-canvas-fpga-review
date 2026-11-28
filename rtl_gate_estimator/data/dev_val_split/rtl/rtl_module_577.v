module rtl_module_577 (
    input wire [7:0] req,
    output reg [2:0] grant,
    output reg valid
);
    always @(*) begin
        valid = 1'b1;
        if (req[7]) grant = 3'd7;
        else if (req[6]) grant = 3'd6;
        else if (req[5]) grant = 3'd5;
        else if (req[4]) grant = 3'd4;
        else if (req[3]) grant = 3'd3;
        else if (req[2]) grant = 3'd2;
        else if (req[1]) grant = 3'd1;
        else if (req[0]) grant = 3'd0;
        else begin
            grant = 3'd0;
            valid = 1'b0;
        end
    end
endmodule
