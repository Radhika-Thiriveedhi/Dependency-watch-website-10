# DependencyWatch Graph Analytics Reference

The graph analytics module quantifies network structural risk independently of due dates.

## Key Metrics
- **Coupling Density (%)**: `edges / (nodes * (nodes - 1)) * 100`
- **Root Tasks**: Starter tasks with zero upstream dependencies.
- **Terminal Sink Tasks**: Release or completion gate tasks with zero downstream dependents.
- **Cycle Edge Percentage**: Share of edges participating in strongly connected components.

## Related Endpoints
- `GET /api/projects/<project_id>/graph-metrics`
- `GET /api/projects/<project_id>/critical-edges`

Verified alongside complete `tests/test_graph_metrics.py` coverage.
