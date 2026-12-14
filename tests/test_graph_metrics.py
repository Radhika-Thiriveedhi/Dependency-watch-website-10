"""Unit and API tests for graph coupling metrics, root/sink detection, and critical edges."""

from __future__ import annotations

from models import Dependency, Project, Task
from services.dependency_engine import (
    compute_graph_coupling_metrics,
    find_root_entry_tasks,
    find_terminal_sink_tasks,
    is_highly_coupled_graph,
)
from tests.conftest import login_as


def test_coupling_metrics_and_root_sink_detection(seeded_app):
    with seeded_app.app_context():
        proj = Project.query.filter_by(code="WEB").first()
        tasks = Task.query.filter_by(project_id=proj.id).all()
        deps = Dependency.query.filter_by(project_id=proj.id).all()
        metrics = compute_graph_coupling_metrics(tasks, deps)
        assert metrics["nodes"] == len(tasks)
        assert 0.0 <= metrics["density_pct"] <= 100.0
        assert len(find_root_entry_tasks(tasks, deps)) >= 1
        assert len(find_terminal_sink_tasks(tasks, deps)) >= 1
        assert compute_graph_coupling_metrics([], [])["nodes"] == 0



def test_highly_coupled_threshold_flag():
    assert is_highly_coupled_graph({"density_pct": 30.0}, threshold_pct=25.0) is True
    assert is_highly_coupled_graph({"density_pct": 10.0}, threshold_pct=25.0) is False



def test_graph_metrics_and_critical_edges_apis(seeded_client, seeded_app):
    login_as(seeded_client, "maya.lin@dependencywatch.local")
    with seeded_app.app_context():
        pid = Project.query.filter_by(code="WEB").first().id

    res_m = seeded_client.get(f"/api/projects/{pid}/graph-metrics")
    assert res_m.status_code == 200
    payload = res_m.get_json()
    assert payload["project_id"] == pid and "density_pct" in payload

    res_c = seeded_client.get(f"/api/projects/{pid}/critical-edges")
    assert res_c.status_code == 200 and "edges" in res_c.get_json()



def test_cycle_edge_summary_helper(seeded_app):
    from services.cycle_detection import summarize_cycle_edges

    with seeded_app.app_context():
        for proj in Project.query.all():
            tasks = Task.query.filter_by(project_id=proj.id).all()
            deps = Dependency.query.filter_by(project_id=proj.id).all()
            summary = summarize_cycle_edges(tasks, deps)
            assert summary["total_edges"] == len(deps)
            assert 0.0 <= summary["cycle_edge_pct"] <= 100.0



def test_graph_endpoints_require_auth_and_handle_404(seeded_client):
    assert seeded_client.get("/api/projects/1/graph-metrics").status_code == 302
    assert seeded_client.get("/api/projects/1/critical-edges").status_code == 302

    login_as(seeded_client, "maya.lin@dependencywatch.local")
    assert seeded_client.get("/api/projects/999999/graph-metrics").status_code == 404
    assert seeded_client.get("/api/projects/999999/critical-edges").status_code == 404



def test_lag_window_and_project_code_validators():
    from utils.validators import is_valid_project_code, validate_lag_window

    assert validate_lag_window(0) is True
    assert validate_lag_window(180) is True
    assert validate_lag_window(181) is False
    assert is_valid_project_code("DW10") is True
    assert is_valid_project_code("bad code") is False
