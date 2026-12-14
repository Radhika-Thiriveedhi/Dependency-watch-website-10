# JSON API Reference

All workspace API endpoints require an authenticated session (except `GET /health`).

| Endpoint | Method | Purpose |
| --- | --- | --- |
| `/health` | `GET` | Liveness and project row count check |
| `/api/portfolio/summary` | `GET` | Aggregate health score, risk counts, and bottleneck totals |
| `/api/projects/<id>/summary` | `GET` | Single project health and deadline slip telemetry |
| `/api/projects/<id>/graph` | `GET` | DAG nodes and edges for interactive SVG graph |
| `/api/risks/portfolio-ranking` | `GET` | Lowest-health projects ordered by urgency |
| `/api/bottlenecks` | `GET` | High fan-out downstream bottleneck hubs |
