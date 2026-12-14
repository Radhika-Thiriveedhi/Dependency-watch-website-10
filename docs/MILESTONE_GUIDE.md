# Milestone Readiness & Overdue Radar Guide

DependencyWatch evaluates milestone gates against live upstream task completion and schedule delays.

## Endpoints
- `GET /api/milestones/readiness`: Portfolio or project-level achieved vs at-risk ratio.
- `GET /api/tasks/overdue-radar`: Prioritized overdue tasks ordered descending by effective delay days.

## Thresholds
- Tasks past their `due_date` without `status == "completed"` surface immediately in the overdue radar.
- Results are bounded via `limit` up to 50 items per request.
