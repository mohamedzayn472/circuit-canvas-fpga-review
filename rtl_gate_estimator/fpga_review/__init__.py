"""FPGA design-change review engine for AICHD Circuit Canvas."""

from .schema import (
    CONFIG_SCHEMA_VERSION,
    ECP5_RESOURCES,
    REVIEW_SCHEMA_VERSION,
    STAGE_ORDER,
)
from .parser import AmbiguousReportError, parse_build_artifact
from .comparator import compare_builds, load_project_config
from .renderers import render_html, render_markdown, write_review_bundle

__all__ = [
    "AmbiguousReportError",
    "CONFIG_SCHEMA_VERSION",
    "ECP5_RESOURCES",
    "REVIEW_SCHEMA_VERSION",
    "STAGE_ORDER",
    "compare_builds",
    "load_project_config",
    "parse_build_artifact",
    "render_html",
    "render_markdown",
    "write_review_bundle",
]
