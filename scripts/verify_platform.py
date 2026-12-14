"""In-memory runtime smoke verification for DependencyWatch seed and risk workflows."""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app, seed_demo_workspace, summarize_workspace_counts
from extensions import db
from models import Project
from services.risk_analysis import run_project_risk_analysis


def run_smoke_verification() -> dict[str, int]:
    """Boot isolated testing app, seed demo workspace, run risk scan, and verify counts."""
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        seed_demo_workspace()
        counts = summarize_workspace_counts()
        assert counts["users"] >= 3
        assert counts["projects"] >= 2
        for proj in Project.query.all():
            analysis = run_project_risk_analysis(proj.id, persist=False, sync_blocks=False)
            assert "health_score" in analysis
        client = app.test_client()
        assert client.get("/health").status_code == 200
        db.session.remove()
        db.drop_all()
            assert counts["tasks"] >= 6
        return counts


if __name__ == "__main__":
    summary = run_smoke_verification()
    print(f"DependencyWatch smoke verification passed: {summary}")
