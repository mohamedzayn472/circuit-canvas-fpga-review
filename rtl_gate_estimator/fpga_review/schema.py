"""Schema definitions, device metadata, stage contracts, and path privacy helpers."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REVIEW_SCHEMA_VERSION = "1.0.0"
CONFIG_SCHEMA_VERSION = "1.0"

_GIT_SHA_RE = re.compile(r"^[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?$")
_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def normalize_git_sha(value: Any) -> Optional[str]:
    """Return lowercase full 40-char (or 64-char) Git commit SHA, or None if missing/abbreviated/invalid."""
    if not isinstance(value, str):
        return None
    clean = value.strip()
    if _GIT_SHA_RE.fullmatch(clean):
        return clean.lower()
    return None


def is_valid_full_git_sha(value: Any) -> bool:
    """Return True only when value is a full 40-char (or 64-char) hexadecimal Git commit SHA."""
    return normalize_git_sha(value) is not None


def normalize_sha256(value: Any) -> Optional[str]:
    """Return lowercase 64-char hex SHA-256 digest, or None if missing/malformed."""
    if not isinstance(value, str):
        return None
    clean = value.strip()
    if _SHA256_RE.fullmatch(clean):
        return clean.lower()
    return None

STAGE_ORDER: Dict[str, int] = {
    "unknown": 0,
    "failed_synthesis": 1,
    "synthesized_only": 2,
    "place_and_route_failed": 3,
    "placed_and_routed": 4,
    "bitstream_packed": 5,
}

STAGE_LABELS: Dict[str, str] = {
    "unknown": "Unknown / incomplete",
    "failed_synthesis": "Synthesis failed",
    "synthesized_only": "Synthesized only (unrouted)",
    "place_and_route_failed": "Place & route failed / incomplete",
    "placed_and_routed": "Placed & routed",
    "bitstream_packed": "Placed, routed & bitstream packed",
}

# Canonical Lattice ECP5 resource types reported by nextpnr-ecp5 --report utilization
ECP5_RESOURCES: List[Dict[str, str]] = [
    {"id": "TRELLIS_COMB", "label": "Combinational LUT4 / Slice logic (TRELLIS_COMB)", "unit": "cells", "category": "logic"},
    {"id": "TRELLIS_FF", "label": "Registers / Flip-Flops (TRELLIS_FF)", "unit": "FFs", "category": "register"},
    {"id": "DP16KD", "label": "18-Kbit EBR Block RAM (DP16KD)", "unit": "blocks", "category": "memory"},
    {"id": "MULT18X18D", "label": "18x18 DSP Multipliers (MULT18X18D)", "unit": "DSPs", "category": "dsp"},
    {"id": "ALU54B", "label": "54-bit ALU Slices (ALU54B)", "unit": "ALUs", "category": "dsp"},
    {"id": "TRELLIS_RAMW", "label": "Distributed RAM Write Blocks (TRELLIS_RAMW)", "unit": "blocks", "category": "memory_dist"},
    {"id": "TRELLIS_IO", "label": "Physical I/O Pads (TRELLIS_IO)", "unit": "pins", "category": "io"},
    {"id": "DCCA", "label": "Clock Buffers (DCCA)", "unit": "buffers", "category": "clock"},
    {"id": "EHXPLLL", "label": "PLLs (EHXPLLL)", "unit": "PLLs", "category": "clock"},
]

ECP5_RESOURCE_MAP: Dict[str, Dict[str, str]] = {item["id"]: item for item in ECP5_RESOURCES}

ECP5_DEVICE_FLAGS: Dict[str, Tuple[str, Dict[str, int]]] = {
    "LFE5U-12F": ("--12k", {"TRELLIS_COMB": 12096, "TRELLIS_FF": 12096, "DP16KD": 32, "MULT18X18D": 28}),
    "LFE5U-25F": ("--25k", {"TRELLIS_COMB": 24288, "TRELLIS_FF": 24288, "DP16KD": 56, "MULT18X18D": 28}),
    "LFE5U-45F": ("--45k", {"TRELLIS_COMB": 43848, "TRELLIS_FF": 43848, "DP16KD": 108, "MULT18X18D": 72}),
    "LFE5U-85F": ("--85k", {"TRELLIS_COMB": 83640, "TRELLIS_FF": 83640, "DP16KD": 208, "MULT18X18D": 156}),
    "LFE5UM-25F": ("--um-25k", {"TRELLIS_COMB": 24288, "TRELLIS_FF": 24288, "DP16KD": 56, "MULT18X18D": 28}),
    "LFE5UM-45F": ("--um-45k", {"TRELLIS_COMB": 43848, "TRELLIS_FF": 43848, "DP16KD": 108, "MULT18X18D": 72}),
    "LFE5UM-85F": ("--um-85k", {"TRELLIS_COMB": 83640, "TRELLIS_FF": 83640, "DP16KD": 208, "MULT18X18D": 156}),
    "LFE5UM5G-25F": ("--um5g-25k", {"TRELLIS_COMB": 24288, "TRELLIS_FF": 24288, "DP16KD": 56, "MULT18X18D": 28}),
    "LFE5UM5G-45F": ("--um5g-45k", {"TRELLIS_COMB": 43848, "TRELLIS_FF": 43848, "DP16KD": 108, "MULT18X18D": 72}),
    "LFE5UM5G-85F": ("--um5g-85k", {"TRELLIS_COMB": 83640, "TRELLIS_FF": 83640, "DP16KD": 208, "MULT18X18D": 156}),
}


def canonical_part_to_device_flag(part: str) -> Optional[str]:
    upper = (part or "").upper()
    for prefix, (flag, _) in ECP5_DEVICE_FLAGS.items():
        if upper.startswith(prefix):
            return flag
    return None


def parse_ecp5_part_descriptor(part: str) -> Dict[str, Any]:
    """Extract family, base density part, speed grade, and package from e.g. LFE5U-25F-6BG381C."""
    clean = (part or "").strip().upper()
    m = re.match(r"^(LFE5U(?:M5G|M)?-\d+F)(?:-([678])([A-Z]+\d+)[A-Z]*)?$", clean)
    if not m:
        return {"family": "ECP5", "part": clean or "unknown", "base_device": clean or "unknown", "speed_grade": None, "package": None}
    base_dev = m.group(1)
    speed = m.group(2)
    pkg_raw = m.group(3)
    pkg_norm = None
    if pkg_raw:
        if pkg_raw.startswith("BG"):
            pkg_norm = "CA" + pkg_raw.replace("BG", "BGA") if not pkg_raw.startswith("BGA") else "CA" + pkg_raw
        else:
            pkg_norm = pkg_raw
    return {
        "family": "ECP5",
        "part": clean,
        "base_device": base_dev,
        "speed_grade": speed,
        "package": pkg_norm,
    }


def sanitize_path_text(raw: Optional[str], anchor: Optional[Path] = None, label: str = "build") -> Optional[str]:
    """Strip workstation-specific home/user directory prefixes for shareable reports."""
    if not raw:
        return None
    text = str(raw).strip()
    if anchor is not None:
        try:
            rel = Path(text).resolve().relative_to(anchor.resolve())
            return f"{label}/{rel.as_posix()}"
        except Exception:
            pass
    norm = text.replace("\\", "/")
    # Strip Windows C:/Users/<user>/... or POSIX /home/<user>/... or /Users/<user>/...
    norm = re.sub(r"^[A-Za-z]:/Users/[^/]+/(?:Desktop/|Documents/|Projects/|workspace/)?", "", norm, flags=re.IGNORECASE)
    norm = re.sub(r"^/(?:home|Users)/[^/]+/", "", norm)
    # Strip Windows AppData/Temp and local OSS-CAD-Suite short paths
    norm = re.sub(r"^AppData/Local/Temp/[^/]+/", "temp/", norm, flags=re.IGNORECASE)
    norm = re.sub(r"^(?:OSS-CA~1|oss-cad-suite)/bin/(?:\.\./)?share/yosys/", "yosys/share/", norm, flags=re.IGNORECASE)
    return norm
