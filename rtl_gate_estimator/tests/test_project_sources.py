"""Synthetic, generated designs only. No reads from user RTL repositories."""
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.local_review import build_pair, validate, resolve_fpga_tool
from fpga_review.comparator import compare_builds


def unit(text, name="example.sv"):
    return {"name":name, "code":text}


def single(folder, *files, **opts):
    r = build_pair(dict(mode="single", mhz=100, candidate=list(files), **opts), folder)
    assert r["mode"] == "single"
    with zipfile.ZipFile(folder/"evidence.zip") as archive:
        assert json.loads(archive.read("review/analysis.json")) == r
        assert not any(s.startswith("base/") for s in archive.namelist())
    return r


@pytest.fixture
def work(tmp_path):
    if not resolve_fpga_tool("yosys") or not resolve_fpga_tool("nextpnr-ecp5"):
        pytest.skip("ECP5 tools required")
    return tmp_path


DUAL = """module dual(input fast,slow,input reset, output reg [7:0] x,y);
always @(posedge fast) if(reset) x<=0; else x<=x+1;
always @(posedge slow) if(reset) y<=1; else y<=y+3;
endmodule"""


@pytest.mark.parametrize("opts", [{}, {"clocks":{"slow":40,"fast":120}}])
def test_two_clocks(work, opts):
    r = single(work,unit(DUAL),**opts)
    assert r["top"] == "dual" and r["verdict"] == "PASS", r["checks"]
    assert {c["clock_name"]:c["target_mhz"] for c in r["clocks"]} == opts.get("clocks",{"slow":100,"fast":100})


def test_unlisted_clock_stays_incomplete(work):
    r = single(work,unit(DUAL),clocks={"fast":100})
    assert r["verdict"] == "INCOMPLETE"


@pytest.mark.parametrize("expr", ["a+b","a*b","a^b","a[0]?a:b","a<<b[2:0]","{8'b0,a}","16'b0"])
def test_combinational(work,expr):
    r = single(work,unit(f"module calc(input [7:0] a,b, output [15:0] y); assign y={expr}; endmodule","calc.v"))
    assert r["verdict"] == "PASS" and r["routed"], r["checks"]
    assert not r["clocks"] and "resources only" in r["scope"]


def test_no_internal_path(work):
    r=single(work,unit("module t(input c,d,output reg q); always @(posedge c) q<=d; endmodule"))
    assert r["verdict"] == "INCOMPLETE",r


def test_block(work):
    r = single(work,unit("""module bus(input clk, input [159:0] a,b, output reg [159:0] q);
    always @(posedge clk) q<=(q ^ a) | b; endmodule"""),block=True)
    assert r["routed"] and r["clocks"],r["checks"]
    assert "Internal block" in r["scope"]


def test_synthesis_preserved_on_io_exhaustion(work):
    r=single(work,unit("module bus(input [199:0] a,output [199:0] b);assign b=~a;endmodule"))
    assert r["verdict"]=="INCOMPLETE" and not r["routed"]
    assert r["provenance"]["synth_cells_flat"]["LUT4"] > 0


def test_slang_package_struct(work):
    if not (Path.home()/"oss-cad-suite/share/yosys/plugins/slang.so").exists():
        pytest.skip("Slang plugin required")
    pkg=unit("package formats; typedef struct packed {logic [7:0] a,b;} word_t; endpackage","lib/formats.sv")
    main=unit("module packed_add(input formats::word_t word,output logic [8:0] out); always_comb out = word.a + word.b; endmodule")
    r=single(work,main,pkg,frontend="slang")
    assert r["top"]=="packed_add" and r["frontend"]=="slang" and r["verdict"]=="PASS"


def test_nested_header_memory_parameters_and_defines(work):
    source=unit('''`include "../include/sizes.vh"
    module rom #(parameter N=2)(input [N-1:0] a,output [7:0] y);
    reg [7:0] mem [0:(1<<N)-1];
    initial $readmemh("table.hex",mem);
    assign y=mem[a] ^ `MASK ^ `BIAS; endmodule''',"rtl/core.v")
    r=single(work,source,unit("`define MASK 8'h10","include/sizes.vh"),
             unit("00 01 12 23 34 45 56 67","table.hex"),candidateParameters={"N":3},defines={"BIAS":2})
    assert r["routed"] and r["provenance"]["parameters"]=={"N":3}


def test_independent_roots(work):
    files=[unit("module a(input x,output y);assign y=~x;endmodule module b(input x,output y);assign y=x;endmodule")]
    with pytest.raises(ValueError,match="Candidates:"):
        single(work,*files)
    p=work/"retry"
    p.mkdir()
    assert single(p,*files,top="b")["top"]=="b"


def test_hierarchy_and_parameters(work):
    files=[unit("module core #(parameter W=4)(input sysclk,output reg [W-1:0] q); always @(posedge sysclk) q<=q+1; endmodule","lib/core.v"),
           unit("module demo #(parameter W=4)(input sysclk,output [W-1:0] y); core #(.W(W)) c(sysclk,y);endmodule","top.v")]
    r=build_pair(dict(mhz=75,base=files,candidate=files,baseParameters={"W":8},candidateParameters={"W":16}),work)
    ff=next(x for x in r["resources"] if x["resource_id"]=="TRELLIS_FF")
    assert (ff["base_used"],ff["candidate_used"])==(8,16)
    assert r["decision"]["verdict"]=="PASS",r["checks"]


@pytest.mark.parametrize("bad",[
    {"defines":{"CMD;":1}},{"candidateParameters":{"WIDTH":"string"}},{"frontend":"bad"},
    {"part":"unsupported"},{"clocks":{"clk":-1}},{"block":1},{"clocks":{"oops!":123}},
    {"candidate":[unit('`include "../outside.vh"')]},
    {"candidate":[unit('initial $readmemh("not-in-project.hex",mem);')]},
    {"candidate":[unit('initial $fopen("out.txt");')]},
    {"candidate":[unit("...", "rtl/../bad.v")]},
])
def test_input_validation(bad):
    with pytest.raises(ValueError):
        validate(dict(mode="single",candidate=[unit("module main;endmodule")],mhz=10)|bad)


@pytest.mark.parametrize("body", [
    "always @(posedge c) if (rst) q<=0; else if (en) q<=q+1;",
    "always @(negedge c or posedge rst) if (rst) q<=0; else q<={q[6:0],a[0]};",
    "always @(posedge c) if (rst) q<=1; else q<={q[6:0],q[7]^q[5]^q[4]^q[3]};",
    "always @(posedge c) if(rst) q<=0; else q<=en ? q-1 : q+1;",
    "always @(posedge c) if(rst) q<=0; else case(q) 0:q<=en; 1:q<=2; 2:q<=3; default:q<=0; endcase",
    "reg [7:0] p; always @(posedge c) begin p<=a; q<=p+q;end",
    "always @(posedge c) if(rst) q<=0; else q<=q==a?0:q+1;",
    "always @(posedge c) if(rst) q<=0; else q<=en?{q[6:0],q[7]}:a;",
    "always @(posedge c) if(rst) q<=0; else if(en) q<=q^a;",
    "always @(posedge c) if(rst) q<=0; else q<=$signed(q) >>> a[1:0];",
], ids=["enable","async_reset","lfsr","up_down","fsm","pipeline","divider","rotate","xor","signed"])
def test_register_patterns(work,body):
    r=single(work,unit("module regs(input c,rst,en,input [7:0] a,output reg [7:0] q); "+body+" endmodule"))
    assert r["routed"] and r["clocks"] and r["verdict"]!="INCOMPLETE",r["checks"]


def test_ram_with_registered_address(work):
    r=single(work,unit("""module mem(input clk,input we,input [7:0] data,output reg [7:0] y);
    reg [7:0] memory [0:511];
    reg [8:0] ptr;
    always @(posedge clk) begin
      if (we) memory[ptr]<=data;
      y<=memory[ptr]; ptr<=ptr+1;
    end
    endmodule"""))
    assert r["routed"] and any(row["resource_id"]=="DP16KD" and row["candidate_used"] for row in r["resources"])


@pytest.mark.parametrize("n", [25,45,85])
def test_devices(work,n):
    r=single(work,unit(DUAL),part=f"LFE5U-{n}F-6BG381C")
    assert r["routed"] and r["verdict"]=="PASS"
    assert r["target"]==f"LFE5U-{n}F-6BG381C"


def test_generated_parameterized_systemverilog(work):
    r=single(work,unit("""module bank #(parameter W=4)(input logic clock,
        input logic [W-1:0] x,output logic [W-1:0] q);
      for(genvar k=0;k<W;k++) begin : banks
        always_ff @(posedge clock) q[k]<=q[k]^x[k];
      end
    endmodule"""), candidateParameters={"W":12})
    assert r["routed"] and next(x["candidate_used"] for x in r["resources"] if x["resource_id"]=="TRELLIS_FF")==12


def test_missing_module(work):
    with pytest.raises(ValueError,match="absent"):
        single(work,unit("module top(input x,output y);absent a(.i(x),.o(y)); endmodule"),top="top")


def test_pair_without_clock(work):
    files=[unit("module alu(input [3:0] a,b,output [4:0] y);assign y=a+b;endmodule")]
    r=build_pair(dict(mhz=100,base=files,candidate=files),work)
    assert not r["clocks"] and r["decision"]["verdict"]=="PASS"
    assert "No timing" in r["decision"]["headline"]


def test_mixed_extensions_share_a_frontend(work):
    r=build_pair(dict(mhz=100,base=[unit(DUAL,"a.v")],candidate=[unit(DUAL,"a.sv")]),work)
    assert r["decision"]["verdict"]=="PASS"


def test_zip_replays_missing_clock_requirement(work):
    files=[unit(DUAL)]
    r=build_pair(dict(mhz=100,clocks={"slow":75},base=files,candidate=files),work)
    assert r["decision"]["verdict"]=="INCOMPLETE"
    with zipfile.ZipFile(work/"evidence.zip") as archive:
        archive.extractall(work/"replay")
    root=work/"replay"
    replay=compare_builds(root/"base",root/"candidate",json.loads((root/"local.json").read_text()))
    assert replay["decision"]["verdict"]=="INCOMPLETE"


def test_expanded_limits_and_comments():
    source = unit('// `include "unused.svh"\n' + "/*" + " " * 1048577 + "*/\n" + DUAL)
    validate(dict(mode="single",candidate=[source]+[unit("",f"h{i}.svh") for i in range(40)],mhz=100))
