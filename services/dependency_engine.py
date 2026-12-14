"""Dependency management, prerequisite blocking checks, and graph builder."""

from __future__ import annotations

from collections import defaultdict, deque

from extensions import db
from models.dependency import Dependency
from models.task import Task
from services.cycle_detection import detect_cycles, would_create_cycle


def task_to_payload_base(task: Task) -> dict:
    """Return canonical task metadata dict shared by graph nodes and timeline bars."""
    return {
        "id": task.id,
        "code": task.task_code,
        "title": task.title,
        "status": task.status,
        "priority": task.priority,
        "duration": task.duration,
        "start_date": task.start_date.isoformat() if task.start_date else None,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "assignee": task.assignee.name if task.assignee else "Unassigned",
    }


def is_dependency_blocking(predecessor: Task, dependency_type: str = "FS") -> bool:
    """
    Evaluate whether an upstream predecessor currently blocks its successor.

    - FS (Finish-to-Start): blocks until predecessor is completed.
    - SS (Start-to-Start): blocks while predecessor has not started (waiting/blocked).
    - FF (Finish-to-Finish): blocks closeout until predecessor is completed.
    - SF (Start-to-Finish): blocks while predecessor has not started.
    """
    dep_type = (dependency_type or "FS").upper()
    if dep_type in ("FS", "FF"):
        return predecessor.status != "completed"
    if dep_type in ("SS", "SF"):
        return predecessor.status in ("waiting", "blocked")
    return predecessor.status != "completed"


def evaluate_task_prerequisites(task: Task, tasks_by_id: dict[int, Task], dependencies: list[Dependency]) -> dict:
    """Inspect all incoming dependencies for a task and identify active blockers."""
    incoming = [d for d in dependencies if d.successor_task_id == task.id]
    prerequisites = []
    blocking = []

    for dep in incoming:
        pred = tasks_by_id.get(dep.predecessor_task_id)
        if not pred:
            continue
        is_blocking = is_dependency_blocking(pred, dep.dependency_type)
        info = {
            "dependency": dep,
            "task": pred,
            "is_blocking": is_blocking,
            "dependency_type": dep.dependency_type,
        }
        prerequisites.append(info)
        if is_blocking:
            blocking.append(info)

    return {
        "prerequisites": prerequisites,
        "blocking_prerequisites": blocking,
        "is_blocked": len(blocking) > 0,
    }


def sync_project_block_statuses(project_id: int, commit: bool = True) -> dict:
    """
    Synchronize task 'blocked' vs 'waiting' states based on prerequisite completion.

    Non-completed tasks with unmet dependencies are marked 'blocked'.
    Tasks currently 'blocked' whose prerequisites are all satisfied revert to 'waiting'.
    """
    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = Dependency.query.filter_by(project_id=project_id).all()
    tasks_by_id = {t.id: t for t in tasks}

    newly_blocked: list[Task] = []
    newly_unblocked: list[Task] = []

    for task in tasks:
        if task.status == "completed":
            continue
        eval_info = evaluate_task_prerequisites(task, tasks_by_id, dependencies)
        has_blockers = eval_info["is_blocked"]

        if has_blockers and task.status != "blocked":
            task.status = "blocked"
            newly_blocked.append(task)
        elif not has_blockers and task.status == "blocked":
            task.status = "waiting"
            newly_unblocked.append(task)

    if commit:
        db.session.commit()

    return {
        "newly_blocked": newly_blocked,
        "newly_unblocked": newly_unblocked,
    }


def topological_sort(tasks: list[Task], dependencies: list[Dependency]) -> tuple[list[int], list[int]]:
    """
    Compute topological execution ordering via Kahn's algorithm.

    Returns (ordered_task_ids, remaining_cyclic_task_ids).
    """
    task_ids = [t.id for t in tasks]
    in_degree = {tid: 0 for tid in task_ids}
    adj: dict[int, list[int]] = defaultdict(list)

    for dep in dependencies:
        if dep.predecessor_task_id in in_degree and dep.successor_task_id in in_degree:
            adj[dep.predecessor_task_id].append(dep.successor_task_id)
            in_degree[dep.successor_task_id] += 1

    queue = deque(sorted(tid for tid, deg in in_degree.items() if deg == 0))
    ordered: list[int] = []

    while queue:
        current = queue.popleft()
        ordered.append(current)
        for nxt in adj.get(current, []):
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    remaining = [tid for tid in task_ids if tid not in set(ordered)]
    return ordered, remaining


def get_task_dependents(task_id: int, dependencies: list[Dependency]) -> dict:
    """Return direct and transitive successor IDs for a task."""
    adj: dict[int, list[int]] = defaultdict(list)
    for dep in dependencies:
        adj[dep.predecessor_task_id].append(dep.successor_task_id)

    direct = list(dict.fromkeys(adj.get(task_id, [])))
    visited: set[int] = set()
    queue = deque(direct)
    while queue:
        curr = queue.popleft()
        if curr in visited or curr == task_id:
            continue
        visited.add(curr)
        for nxt in adj.get(curr, []):
            if nxt not in visited and nxt != task_id:
                queue.append(nxt)

    return {
        "direct_ids": direct,
        "transitive_ids": sorted(visited),
    }


def create_dependency(
    project_id: int,
    predecessor_id: int,
    successor_id: int,
    dependency_type: str = "FS",
    lag_days: int = 0,
    notes: str = "",
    allow_cycle: bool = False,
) -> tuple[Dependency | None, str | None]:
    """
    Create a validated dependency link inside a project.

    Returns (dependency, error_message). Rejects circular links unless allow_cycle=True.
    """
    if predecessor_id == successor_id:
        return None, "A task cannot depend on itself."

    pred = db.session.get(Task, predecessor_id)
    succ = db.session.get(Task, successor_id)
    if not pred or not succ:
        return None, "Both selected tasks must exist."
    if pred.project_id != project_id or succ.project_id != project_id:
        return None, "Dependencies can only link tasks within the same project."

    existing = Dependency.query.filter_by(
        predecessor_task_id=predecessor_id,
        successor_task_id=successor_id,
    ).first()
    if existing:
        return None, f"'{pred.title}' already feeds '{succ.title}'."

    tasks = Task.query.filter_by(project_id=project_id).all()
    dependencies = Dependency.query.filter_by(project_id=project_id).all()

    creates_cycle, _, cycle_chain = would_create_cycle(
        tasks, dependencies, predecessor_id, successor_id
    )
    if creates_cycle and not allow_cycle:
        return (
            None,
            f"Circular dependency blocked: {cycle_chain}. Resolve the loop or enable cycle simulation.",
        )

    dep = Dependency(
        project_id=project_id,
        predecessor_task_id=predecessor_id,
        successor_task_id=successor_id,
        dependency_type=(dependency_type or "FS").upper(),
        lag_days=int(lag_days or 0),
        notes=(notes or "").strip(),
    )
    db.session.add(dep)
    db.session.commit()

    sync_project_block_statuses(project_id, commit=True)
    return dep, None


def build_dependency_graph(
    tasks: list[Task],
    dependencies: list[Dependency],
    critical_ids: set[int] | None = None,
    cycle_info: dict | None = None,
    task_risk_map: dict | None = None,
) -> dict:
    """
    Construct a layered DAG payload for interactive rendering in dependency_graph.js.
    """
    critical_ids = critical_ids or set()
    cycle_info = cycle_info or detect_cycles(tasks, dependencies)
    cycle_task_ids = cycle_info.get("cycle_task_ids", set())
    cycle_edge_ids = cycle_info.get("cycle_edge_ids", set())
    task_risk_map = task_risk_map or {}

    tasks_by_id = {t.id: t for t in tasks}
    in_adj: dict[int, list[int]] = defaultdict(list)
    out_adj: dict[int, list[int]] = defaultdict(list)

    for dep in dependencies:
        if dep.predecessor_task_id in tasks_by_id and dep.successor_task_id in tasks_by_id:
            out_adj[dep.predecessor_task_id].append(dep.successor_task_id)
            in_adj[dep.successor_task_id].append(dep.predecessor_task_id)

    ordered, remaining = topological_sort(tasks, dependencies)
    layers: dict[int, int] = {tid: 0 for tid in tasks_by_id}

    for tid in ordered:
        preds = in_adj.get(tid, [])
        if preds:
            layers[tid] = max(layers[p] + 1 for p in preds)

    max_layer = max(layers.values(), default=0)
    for idx, tid in enumerate(remaining):
        layers[tid] = max_layer + 1 + (idx % 2)

    nodes = []
    for task in tasks:
        risk_meta = task_risk_map.get(task.id, {})
        base_node = task_to_payload_base(task)
        base_node.update(
            {
                "is_critical": task.id in critical_ids,
                "in_cycle": task.id in cycle_task_ids,
                "is_overdue": task.is_overdue,
                "in_degree": len(in_adj.get(task.id, [])),
                "out_degree": len(out_adj.get(task.id, [])),
                "layer": layers.get(task.id, 0),
                "risk_score": round(risk_meta.get("score", 0), 1),
                "risk_level": risk_meta.get("level", "low"),
            }
        )
        nodes.append(base_node)

    edges = []
    for dep in dependencies:
        pred = tasks_by_id.get(dep.predecessor_task_id)
        succ = tasks_by_id.get(dep.successor_task_id)
        if not pred or not succ:
            continue
        is_crit_edge = dep.predecessor_task_id in critical_ids and dep.successor_task_id in critical_ids
        edges.append(
            {
                "id": dep.id,
                "source": dep.predecessor_task_id,
                "target": dep.successor_task_id,
                "dependency_type": dep.dependency_type,
                "lag_days": dep.lag_days,
                "is_critical": is_crit_edge,
                "in_cycle": dep.id in cycle_edge_ids,
                "is_blocking": is_dependency_blocking(pred, dep.dependency_type),
            }
        )

    return {
        "nodes": nodes,
        "edges": edges,
        "has_cycle": cycle_info.get("has_cycle", False),
        "cycles": cycle_info.get("cycles", []),
    }



def summarize_dependency_types(dependencies: list[Dependency]) -> dict[str, int]:
    """Count dependencies grouped by link type (FS, SS, FF, SF)."""
    counts = {"FS": 0, "SS": 0, "FF": 0, "SF": 0}
    for dep in dependencies:
        key = (dep.dependency_type or "FS").upper()
        counts[key] = counts.get(key, 0) + 1
    return counts



def compute_graph_coupling_metrics(tasks: list[Task], dependencies: list[Dependency]) -> dict:
    """Calculate edge density and isolated-task counts for a project DAG."""
    node_count = len(tasks)
    if node_count == 0:
        return {"nodes": 0, "edges": 0, "density_pct": 0.0, "isolated_tasks": 0}
    connected_ids: set[int] = set()
    valid_edges = 0
    task_ids = {t.id for t in tasks}
    for dep in dependencies:
        if dep.predecessor_task_id in task_ids and dep.successor_task_id in task_ids:
            valid_edges += 1
            connected_ids.add(dep.predecessor_task_id)
            connected_ids.add(dep.successor_task_id)
    max_possible = node_count * (node_count - 1) if node_count > 1 else 1
    density = round((valid_edges / max_possible) * 100.0, 2) if node_count > 1 else 0.0
    return {
        "nodes": node_count,
        "edges": valid_edges,
        "density_pct": density,
        "isolated_tasks": len(task_ids - connected_ids),
    }



def is_highly_coupled_graph(metrics: dict, threshold_pct: float = 25.0) -> bool:
    """Flag networks whose edge density meets or exceeds threshold_pct."""
    return float(metrics.get("density_pct", 0.0)) >= float(threshold_pct)



def find_terminal_sink_tasks(tasks: list[Task], dependencies: list[Dependency]) -> list[Task]:
    """Return tasks that have zero outgoing downstream dependencies."""
    predecessors = {d.predecessor_task_id for d in dependencies}
    return [t for t in tasks if t.id not in predecessors]



def find_root_entry_tasks(tasks: list[Task], dependencies: list[Dependency]) -> list[Task]:
    """Return starter tasks that have zero incoming prerequisite dependencies."""
    successors = {d.successor_task_id for d in dependencies}
    return [t for t in tasks if t.id not in successors]
