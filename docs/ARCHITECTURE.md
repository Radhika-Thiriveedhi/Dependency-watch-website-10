# DependencyWatch Architecture

DependencyWatch uses a layered Flask modular monolith architecture:

1. **Models (`models/`)**: SQLAlchemy ORM models backed by declarative timestamp mixins (`models/mixins.py`).
2. **Services (`services/`)**: Pure graph and scheduling algorithms (`cycle_detection.py`, `critical_path.py`, `dependency_engine.py`, `impact_analysis.py`, `risk_analysis.py`, `schedule_analysis.py`, `report_service.py`).
3. **Routes (`routes/`)**: Role-guarded blueprints with JSON API telemetry and HTML templates via Jinja2 macros (`templates/_macros.html`).
