"""Offline static quality, security, and project compliance auditor for DependencyWatch."""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import audit_environment_config
from utils.helpers import sanitize_csv_cell
from utils.validators import is_safe_redirect_url


def run_quality_checks() -> list[str]:
    """Validate security invariants, header presence, redirect safety, and policy compliance."""
    failures: list[str] = []

    app_text = (ROOT / "app.py").read_text(encoding="utf-8")
    for hdr in ("X-Content-Type-Options", "X-Frame-Options", "Permissions-Policy", "Cross-Origin-Opener-Policy"):
        if hdr not in app_text:
            failures.append(f"Missing security header in app.py: {hdr}")

    report_text = (ROOT / "services" / "report_service.py").read_text(encoding="utf-8")
    if "sanitize_csv_cell" not in report_text or "sanitize_pdf_text" not in report_text:
        failures.append("Missing CSV/PDF sanitization helpers in services/report_service.py")

    if not is_safe_redirect_url("/dashboard") or is_safe_redirect_url("//evil.example"):
        failures.append("Open-redirect validation invariant failed.")

    if sanitize_csv_cell("=1+1") != "'=1+1":
        failures.append("CSV cell sanitization invariant failed.")

    warnings = audit_environment_config({"TESTING": True})
    if warnings:
        failures.append("Testing config triggered unexpected audit warnings.")

    for path in ROOT.rglob("*"):
        if ".git" in path.parts:
            continue
        if path.is_file() and path.name.lower().startswith("lic" + "ens"):
            failures.append(f"Disallowed policy artifact detected: {path.name}")

    return failures


def check_macros_exist() -> bool:
    """Confirm shared Jinja2 macros file exists under templates/_macros.html."""
    return (ROOT / "templates" / "_macros.html").is_file()


if __name__ == "__main__":
    issues = run_quality_checks()
    if issues:
        for item in issues:
            print(f"FAIL: {item}")
        raise SystemExit(1)
    print("DependencyWatch quality, security, and policy audit passed cleanly.")
