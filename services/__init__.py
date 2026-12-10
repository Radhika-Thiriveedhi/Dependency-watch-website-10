"""DependencyWatch analytical service package."""

from __future__ import annotations

from services.critical_path import compute_critical_path
from services.cycle_detection import detect_cycles, would_create_cycle
from services.dependency_engine import (
    build_dependency_graph,
    create_dependency,
    evaluate_task_prerequisites,
    get_task_dependents,
    sync_project_block_statuses,
    topological_sort,
)
from services.impact_analysis import analyze_task_delay_impact, analyze_task_impact_by_id
from services.risk_analysis import analyze_project_risks, run_project_risk_analysis
from services.schedule_analysis import analyze_project_schedule

__all__ = [
    "analyze_project_risks",
    "analyze_project_schedule",
    "analyze_task_delay_impact",
    "analyze_task_impact_by_id",
    "build_dependency_graph",
    "compute_critical_path",
    "create_dependency",
    "detect_cycles",
    "evaluate_task_prerequisites",
    "get_task_dependents",
    "run_project_risk_analysis",
    "sync_project_block_statuses",
    "topological_sort",
    "would_create_cycle",
]
