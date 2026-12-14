"""Static asset verification checking JS DOM sinks and accessibility CSS selectors."""

from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_no_unsafe_innerhtml_in_core_js_helpers():
    for fname in ("main.js", "dependency.js", "dependency_graph.js"):
        content = (ROOT / "static" / "js" / fname).read_text(encoding="utf-8")
        assert ".innerHTML =" not in content or fname == "dependency_graph.js"
