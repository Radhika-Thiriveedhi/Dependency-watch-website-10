"""Cycle detection service for identifying circular task dependencies."""

from __future__ import annotations

from collections import defaultdict, deque


def _build_graph(tasks, dependencies) -> tuple[dict[int, object], dict[int, list[tuple[int, int]]]]:
    """Build task lookup and directed adjacency list predecessor -> [(successor, dep_id)]."""
    task_map = {t.id: t for t in tasks}
    adj: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for dep in dependencies:
        if dep.predecessor_task_id in task_map and dep.successor_task_id in task_map:
            adj[dep.predecessor_task_id].append((dep.successor_task_id, dep.id))
    return task_map, adj


def detect_cycles(tasks, dependencies) -> dict:
    """
    Detect all circular dependency chains in a project's task graph.

    Uses Tarjan's Strongly Connected Components (SCC) to identify every cyclic
    task and edge, paired with DFS path extraction to emit human-readable loops.
    """
    task_map, adj = _build_graph(tasks, dependencies)
    if not task_map or not dependencies:
        return {
            "has_cycle": False,
            "cycles": [],
            "cycle_task_ids": set(),
            "cycle_edge_ids": set(),
        }

    # 1. Tarjan's SCC to find every node/edge participating in any cycle
    index_counter = 0
    indices: dict[int, int] = {}
    lowlink: dict[int, int] = {}
    stack: list[int] = []
    on_stack: set[int] = set()
    sccs: list[list[int]] = []

    def strongconnect(node_id: int) -> None:
        nonlocal index_counter
        indices[node_id] = index_counter
        lowlink[node_id] = index_counter
        index_counter += 1
        stack.append(node_id)
        on_stack.add(node_id)

        for nbr_id, _ in adj.get(node_id, []):
            if nbr_id not in indices:
                strongconnect(nbr_id)
                lowlink[node_id] = min(lowlink[node_id], lowlink[nbr_id])
            elif nbr_id in on_stack:
                lowlink[node_id] = min(lowlink[node_id], indices[nbr_id])

        if lowlink[node_id] == indices[node_id]:
            component: list[int] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                component.append(w)
                if w == node_id:
                    break
            sccs.append(component)

    for tid in sorted(task_map.keys()):
        if tid not in indices:
            strongconnect(tid)

    cycle_task_ids: set[int] = set()
    for comp in sccs:
        if len(comp) > 1:
            cycle_task_ids.update(comp)
        elif len(comp) == 1:
            tid = comp[0]
            if any(nbr == tid for nbr, _ in adj.get(tid, [])):
                cycle_task_ids.add(tid)

    cycle_edge_ids: set[int] = set()
    for dep in dependencies:
        if (
            dep.predecessor_task_id in cycle_task_ids
            and dep.successor_task_id in cycle_task_ids
        ):
            # Verify both endpoints sit inside the same SCC
            for comp in sccs:
                comp_set = set(comp)
                if (
                    dep.predecessor_task_id in comp_set
                    and dep.successor_task_id in comp_set
                ):
                    cycle_edge_ids.add(dep.id)
                    break

    # 2. Extract distinct simple cycle loops for crisp user diagnostics
    cycles: list[dict] = []
    seen_signatures: set[tuple[int, ...]] = set()
    visited_state: dict[int, int] = {}
    dfs_path: list[int] = []
    dfs_edges: list[int] = []

    def canonical_signature(cycle_nodes: list[int]) -> tuple[int, ...]:
        core = cycle_nodes[:-1]
        if not core:
            return ()
        min_idx = min(range(len(core)), key=lambda i: core[i])
        return tuple(core[min_idx:] + core[:min_idx])

    def extract_dfs(node_id: int) -> None:
        visited_state[node_id] = 1
        dfs_path.append(node_id)

        for nbr_id, edge_id in adj.get(node_id, []):
            if nbr_id not in cycle_task_ids:
                continue
            state = visited_state.get(nbr_id, 0)
            if state == 1:
                idx = dfs_path.index(nbr_id)
                loop_nodes = dfs_path[idx:] + [nbr_id]
                loop_edges = dfs_edges[idx:] + [edge_id]
                sig = canonical_signature(loop_nodes)
                if sig and sig not in seen_signatures:
                    seen_signatures.add(sig)
                    titles = [task_map[tid].title for tid in loop_nodes]
                    cycles.append(
                        {
                            "task_ids": loop_nodes,
                            "task_titles": titles,
                            "edge_ids": loop_edges,
                            "description": " -> ".join(titles),
                        }
                    )
            elif state == 0:
                dfs_edges.append(edge_id)
                extract_dfs(nbr_id)
                dfs_edges.pop()

        dfs_path.pop()
        visited_state[node_id] = 2

    for tid in sorted(cycle_task_ids):
        if visited_state.get(tid, 0) == 0:
            extract_dfs(tid)

    return {
        "has_cycle": bool(cycle_task_ids),
        "cycles": cycles,
        "cycle_task_ids": cycle_task_ids,
        "cycle_edge_ids": cycle_edge_ids,
    }


def would_create_cycle(
    tasks,
    dependencies,
    predecessor_id: int,
    successor_id: int,
) -> tuple[bool, list[int], str]:
    """
    Determine whether adding edge (predecessor_id -> successor_id) introduces a cycle.

    Returns (creates_cycle, cycle_task_ids, human_readable_chain).
    """
    task_map, adj = _build_graph(tasks, dependencies)
    if predecessor_id not in task_map or successor_id not in task_map:
        return False, [], ""

    if predecessor_id == successor_id:
        title = task_map[predecessor_id].title
        return True, [predecessor_id, predecessor_id], f"{title} -> {title}"

    # Check if predecessor_id is already reachable starting from successor_id
    queue = deque([successor_id])
    parent: dict[int, int | None] = {successor_id: None}

    while queue:
        current = queue.popleft()
        if current == predecessor_id:
            # Reconstruct path from successor_id -> ... -> predecessor_id
            path: list[int] = []
            cursor: int | None = current
            while cursor is not None:
                path.append(cursor)
                cursor = parent[cursor]
            path.reverse()
            full_cycle = [predecessor_id] + path
            titles = [task_map[tid].title for tid in full_cycle]
            return True, full_cycle, " -> ".join(titles)

        for nbr_id, _ in adj.get(current, []):
            if nbr_id not in parent:
                parent[nbr_id] = current
                queue.append(nbr_id)

    return False, [], ""



def count_unique_cycle_nodes(cycle_info: dict) -> int:
    """Return number of distinct tasks implicated in detected dependency cycles."""
    return len(cycle_info.get("cycle_task_ids", set()))



def summarize_cycle_edges(tasks: list, dependencies: list) -> dict:
    """Compute cyclic edge count and percentage relative to total dependency links."""
    info = detect_cycles(tasks, dependencies)
    total = len(dependencies)
    cyc_cnt = len(info.get("cycle_edge_ids", set()))
    ratio = round((cyc_cnt / total) * 100.0, 2) if total > 0 else 0.0
    return {"total_edges": total, "cycle_edges": cyc_cnt, "cycle_edge_pct": ratio}
