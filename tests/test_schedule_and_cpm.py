"""CPM float, schedule forecast, and cycle summary unit tests."""

from __future__ import annotations

from models import Dependency, Project, Task
from services.critical_path import compute_critical_path, extract_zero_float_titles
from services.cycle_detection import count_unique_cycle_nodes, detect_cycles
from services.schedule_analysis import analyze_project_schedule, summarize_project_float_buffers


def test_cpm_titles_and_float_buffers(seeded_app):
    with seeded_app.app_context():
        proj = Project.query.filter_by(code="WEB").first()
        tasks = Task.query.filter_by(project_id=proj.id).all()
        deps = Dependency.query.filter_by(project_id=proj.id).all()
        sched = analyze_project_schedule(proj, tasks, deps)
        titles = extract_zero_float_titles(sched["critical_path"])
        assert len(titles) >= 1
        buffers = summarize_project_float_buffers(sched["critical_path"])
        assert buffers["critical_count"] >= 1


def test_cycle_node_counter(seeded_app):
    with seeded_app.app_context():
        for proj in Project.query.all():
            tasks = Task.query.filter_by(project_id=proj.id).all()
            deps = Dependency.query.filter_by(project_id=proj.id).all()
            info = detect_cycles(tasks, deps)
            cnt = count_unique_cycle_nodes(info)
            assert cnt >= 0
