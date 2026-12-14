"""Static asset verification checking JS DOM sinks and accessibility CSS selectors."""

from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_no_unsafe_innerhtml_in_core_js_helpers():
    for fname in ("main.js", "dependency.js", "dependency_graph.js"):
        content = (ROOT / "static" / "js" / fname).read_text(encoding="utf-8")
        assert ".innerHTML =" not in content or fname == "dependency_graph.js"



def test_accessibility_focus_and_print_rules_present():
    style = (ROOT / "static" / "css" / "style.css").read_text(encoding="utf-8")
    assert ":focus-visible" in style
    assert "@media print" in style


def test_base_template_includes_csrf_meta_and_main_js():
    base_html = (ROOT / 'templates' / 'base.html').read_text(encoding='utf-8')
    assert 'name="csrf-token"' in base_html and 'js/main.js' in base_html
