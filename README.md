# DependencyWatch — Project Dependency Risk Detector

DependencyWatch is a Flask + SQLite web application designed for engineering leads and project managers to map task dependencies, catch circular loops before execution stalls, compute critical paths, and simulate downstream delay impact across schedules and milestones.

## Core Analysis Capabilities

- **Dependency Engine (`services/dependency_engine.py`)**: Maps directed `FS`, `SS`, `FF`, and `SF` links, evaluates active prerequisite blockers, automatically synchronizes `blocked` / `waiting` task states, and generates topological DAG graph payloads.
- **Circular Dependency Detection (`services/cycle_detection.py`)**: Uses Tarjan's Strongly Connected Components and DFS path extraction to detect impossible task cycles (`A -> B -> C -> A`) and pre-check candidate links before saving.
- **Risk Analysis Engine (`services/risk_analysis.py`)**: Scores task and project risk levels (`0–100`), detects high fan-out bottleneck hubs, flags overdue multipliers, and calculates a live Project Health Index.
- **Delay Impact Simulator (`services/impact_analysis.py`)**: Traces downstream blast radius for any task delay (`+N` days), accounting for calendar buffers between tasks, threatened milestones, and overall deadline slip.
- **Critical Path Method (`services/critical_path.py`)**: Runs forward/backward passes to compute Early Start, Early Finish, Late Start, Late Finish, and Total Float, isolating zero-slack tasks.
- **Schedule Comparison (`services/schedule_analysis.py`)**: Detects sequence overlaps, compressed duration windows, and deadline breaches, feeding the interactive Gantt timeline.
- **Reports & Exports (`services/report_service.py`)**: Exports real PDF audit reports (ReportLab), CSV risk matrices, JSON telemetry snapshots, and PNG task risk exposure charts under `exports/`.

## Quick Start

```bash
cd DependencyWatch
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser. On first launch, DependencyWatch creates `instance/dependencywatch.db` and seeds three sample projects (including a Website Launch dependency chain, an overdue Cloud Migration bottleneck, and a Partner Portal circular loop demo) plus quick demo workspace access:

- **Program Manager Demo**: `maya.lin@dependencywatch.local` / `DemoPass123!`
- **Engineering Lead Demo**: `rohan.kapoor@dependencywatch.local` / `DemoPass123!`

## Running Tests

```bash
pytest -v
```

## Quality Assurance & Architecture Docs

- Architecture & API: [Architecture](docs/ARCHITECTURE.md), [API Reference](docs/API_REFERENCE.md)
- Security & Testing: [Security](docs/SECURITY.md), [Testing](docs/TESTING.md), [Engine Design](docs/ENGINE_DESIGN.md)
- Automated verification:
  - `python scripts/check_quality.py`
  - `python scripts/verify_platform.py`
  - `pytest -v`

- Zero multi-line code or HTML duplication enforced via SQLAlchemy mixins and Jinja2 macros.
