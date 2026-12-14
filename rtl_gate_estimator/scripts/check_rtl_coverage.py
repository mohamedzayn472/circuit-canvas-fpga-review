"""Run the local analysis workflow against each real RTL design shipped here."""
import json
import tempfile
from pathlib import Path
from scripts.local_review import build_pair

HERE = Path(__file__).resolve().parents[1]
RTL = HERE / "data" / "real_rtl"
DEPENDENCIES = {
    "uart": ["uart_tx", "uart_rx"],
    "arbiter": ["priority_encoder"],
    "axis_arb_mux": ["arbiter", "priority_encoder"],
    "axis_gmii_rx": ["lfsr"],
    "axis_gmii_tx": ["lfsr"],
    "axis_pipeline_register": ["axis_register"],
    "i2c_master_axil": ["axis_fifo", "i2c_master"],
}


def main():
    temp = HERE / "temp"
    temp.mkdir(exist_ok=True)
    results = []
    for project in sorted(RTL.glob("*.v")):
        files = [project] + [RTL/(dep+".v") for dep in DEPENDENCIES.get(project.stem, [])]
        sources = [{"name":f.name,"code":f.read_text(encoding="utf-8")} for f in files]
        with tempfile.TemporaryDirectory(dir=temp) as directory:
            row = {"file":project.name}
            try:
                r = build_pair(dict(mode="single", mhz=100, candidate=sources), Path(directory))
                row.update({key:r[key] for key in ("top","verdict","frontend","routed","clocks")})
                row["issues"] = [c["message"] for c in r["checks"] if c["status"] != "PASS"]
                row["primitives"] = r["provenance"]["synth_cells_flat"]
                row["tools"] = r["tools"]
            except (ValueError, OSError) as exc:
                row["error"] = str(exc)
            print(project.name, row.get("verdict"), row.get("frontend"), row.get("routed"),
                  str(row.get("error") or row.get("issues"))[:220], flush=True)
            results.append(row)
    (temp/"rtl_coverage.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print("Routed", sum(bool(r.get("routed")) for r in results), "of", len(results))
    return int(not results or any(not r.get("routed") for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
