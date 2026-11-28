module rtl_module_599 (
    input wire [15:0] req,
    output reg [3:0] grant,
    output reg valid
);
    always @(*) begin
        valid = 1'b1;
        if (req[15]) grant = 4'd15;
        else if (req[14]) grant = 4'd14;
        else if (req[13]) grant = 4'd13;
        else if (req[12]) grant = 4'd12;
        else if (req[11]) grant = 4'd11;
        else if (req[10]) grant = 4'd10;
        else if (req[9]) grant = 4'd9;
        else if (req[8]) grant = 4'd8;
        else if (req[7]) grant = 4'd7;
        else if (req[6]) grant = 4'd6;
        else if (req[5]) grant = 4'd5;
        else if (req[4]) grant = 4'd4;
        else if (req[3]) grant = 4'd3;
        else if (req[2]) grant = 4'd2;
        else if (req[1]) grant = 4'd1;
        else if (req[0]) grant = 4'd0;
        else begin
            grant = 4'd0;
            valid = 1'b0;
        end
    end
endmodule
