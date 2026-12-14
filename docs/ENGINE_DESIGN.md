# Dependency & Critical Path Engine Notes

- **Dependency Link Semantics**: Supports `FS`, `SS`, `FF`, and `SF` links with signed lag days bounded in `[-30, 180]`.
- **Tarjan Cycle Detection**: Isolates strongly connected components so cyclic task subgraphs cannot hang critical-path forward/backward passes.
- **Health Score Model**: Blends circularity penalties, overdue exposure, bottleneck fan-out, and blocked task counts into a `[0, 100]` Project Health Index.
