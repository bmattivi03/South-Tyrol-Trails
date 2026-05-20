import heapq


def astar_search(graph, start_node_id, goal_node_id):
    open_heap = []
    heapq.heappush(open_heap, (0.0, start_node_id))

    came_from = {}
    g_score = {start_node_id: 0.0}
    closed = set()

    while open_heap:
        _, current = heapq.heappop(open_heap)
        if current in closed:
            continue
        if current == goal_node_id:
            return reconstruct_path(came_from, current), g_score[current]

        closed.add(current)
        current_cost = g_score[current]

        for edge in graph["adjacency"].get(current, []):
            neighbor = edge["to"]
            tentative_cost = current_cost + edge["distance_m"]
            if tentative_cost >= g_score.get(neighbor, float("inf")):
                continue

            came_from[neighbor] = current
            g_score[neighbor] = tentative_cost
            priority = tentative_cost + heuristic(graph, neighbor, goal_node_id)
            heapq.heappush(open_heap, (priority, neighbor))

    return None, None


def heuristic(graph, left_node_id, right_node_id):
    left = graph["nodes"][left_node_id]
    right = graph["nodes"][right_node_id]
    return graph["distance_fn"](left["lat"], left["lon"], right["lat"], right["lon"])


def reconstruct_path(came_from, current):
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path
