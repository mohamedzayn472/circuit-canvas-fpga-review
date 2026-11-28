"""Measure FPGA comparison + report rendering latency on real native ECP5 build directories."""

from __future__ import annotations

import json
import os
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from fpga_review.comparator import compare_builds, load_project_config
from fpga_review.renderers import write_review_bundle


def _dir_size_bytes(path: Path) -> int:
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def main() -> int:
    base_dir = REPO_ROOT / "examples" / "streaming_daq" / "builds" / "rev_a_fifo16"
    cand_dir = REPO_ROOT / "examples" / "streaming_daq" / "builds" / "rev_b_fifo512"
    cfg_path = REPO_ROOT / "examples" / "streaming_daq" / "daq_project.yaml"
    config = load_project_config(cfg_path)

    iterations = 30
    timings_ms = []
    out_sizes = {}
    with tempfile.TemporaryDirectory() as td:
        for idx in range(iterations):
            t0 = time.perf_counter()
            review = compare_builds(base_dir, cand_dir, config, config_name=str(cfg_path))
            paths = write_review_bundle(review, Path(td) / f"run_{idx}")
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            timings_ms.append(elapsed_ms)
            if idx == 0:
                out_sizes = {k: p.stat().st_size for k, p in paths.items()}

    timings_sorted = sorted(timings_ms)
    p95_idx = min(len(timings_sorted) - 1, int(0.95 * len(timings_sorted)))

    base_meta = json.loads((base_dir / "build_meta.json").read_text(encoding="utf-8"))
    cand_meta = json.loads((cand_dir / "build_meta.json").read_text(encoding="utf-8"))

    result = {
        "benchmark_name": "fpga_review_compare_and_render",
        "iterations": iterations,
        "target_threshold_ms": 10000.0,
        "meets_10s_target": timings_sorted[p95_idx] < 10000.0,
        "comparison_latency_ms": {
            "min": round(timings_sorted[0], 3),
            "median": round(statistics.median(timings_sorted), 3),
            "mean": round(statistics.mean(timings_sorted), 3),
            "p95": round(timings_sorted[p95_idx], 3),
            "max": round(timings_sorted[-1], 3),
        },
        "artifact_context": {
            "base_dir_bytes": _dir_size_bytes(base_dir),
            "candidate_dir_bytes": _dir_size_bytes(cand_dir),
            "emitted_bundle_bytes": out_sizes,
            "base_native_pnr_build_seconds": base_meta.get("elapsed_seconds"),
            "candidate_native_pnr_build_seconds": cand_meta.get("elapsed_seconds"),
        },
        "environment": {
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "cpu_count": os.cpu_count(),
        },
    }

    out_path = BACKEND_ROOT / "results" / "review_latency_benchmark.json"
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
