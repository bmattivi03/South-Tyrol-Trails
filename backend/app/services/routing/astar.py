"""
A* path search over the hiking trail graph.

The graph singleton must NOT be mutated per-query (thread-safety).
Virtual snap nodes and their edges are passed via `extra_edges` instead.

extra_edges layout:
    {
        "__nodes__": {
            "vs": {"lat": ..., "lon": ...},  # virtual start
            "ve": {"lat": ..., "lon": ...},  # virtual end
        },
        "vs":  [{"to": node_id, "distance_m": x, "kind": "snap"}, ...],
        "ve":  [{"to": node_id, "distance_m": x, "kind": "snap"}, ...],
        node_id_a: [{"to": "vs", "distance_m": x, "kind": "snap"}],
        node_id_b: [{"to": "vs", ...}],
        node_id_c: [{"to": "ve", ...}],
        node_id_d: [{"to": "ve", ...}],
    }
"""

import heapq
from typing import Optional


def astar_search(
    graph: dict,
    start_node_id: str,
    goal_node_id: str,
    extra_edges: Optional[dict] = None,
) -> tuple[Optional[list[str]], Optional[float]]:
    extra_edges = extra_edges or {}
    virtual_nodes: dict = extra_edges.get("__nodes__", {})

    open_heap: list = []
    heapq.heappush(open_heap, (0.0, start_node_id))

    came_from: dict[str, str] = {}
    g_score: dict[str, float] = {start_node_id: 0.0}
    closed: set[str] = set()

    while open_heap:
        _, current = heapq.heappop(open_heap)
        if current in closed:
            continue
        if current == goal_node_id:
            return _reconstruct(came_from, current), g_score[current]

        closed.add(current)
        current_cost = g_score[current]

        neighbors = list(graph["adjacency"].get(current, [])) + extra_edges.get(current, [])
        for edge in neighbors:
            neighbor = edge["to"]
            tentative = current_cost + edge["distance_m"]
            if tentative >= g_score.get(neighbor, float("inf")):
                continue
            came_from[neighbor] = current
            g_score[neighbor] = tentative
            h = _heuristic(graph, virtual_nodes, neighbor, goal_node_id)
            heapq.heappush(open_heap, (tentative + h, neighbor))

    return None, None


def _heuristic(graph: dict, virtual_nodes: dict, a: str, b: str) -> float:
    nodes = graph["nodes"]
    na = virtual_nodes.get(a) or nodes.get(a)
    nb = virtual_nodes.get(b) or nodes.get(b)
    if na is None or nb is None:
        return 0.0
    return graph["distance_fn"](na["lat"], na["lon"], nb["lat"], nb["lon"])


def _reconstruct(came_from: dict, current: str) -> list[str]:
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path
