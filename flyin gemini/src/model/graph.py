import heapq
import math
from src.model.models import ParsedMap, Graph, Zone


def build_graph(parsed: ParsedMap) -> Graph:
    """Construct a Graph instance from a ParsedMap."""
    assert parsed.start_hub is not None and parsed.end_hub is not None
    graph = Graph()
    graph.add_zone(parsed.start_hub, unlimited=True)
    graph.add_zone(parsed.end_hub, unlimited=True)
    for spec in parsed.hub:
        graph.add_zone(spec, unlimited=False)
    for conn_spec in parsed.connection:
        graph.add_connection(conn_spec)
    graph.start = graph.zones[parsed.start_hub.name]
    graph.end = graph.zones[parsed.end_hub.name]
    return graph


def move_cost(zone: Zone) -> int:
    """Return actual simulation turn cost to enter a zone."""
    return 2 if zone.zone_type == "restricted" else 1


def heuristic_cost(zone: Zone) -> float:
    """Return routing weight favoring priority zones over normal zones."""
    if zone.zone_type == "restricted":
        return 2.0
    if zone.zone_type == "priority":
        return 0.999
    return 1.0


def compute_distances_to_end(graph: Graph) -> dict[str, float]:
    """Run reverse Dijkstra from graph.end to get weighted cost-to-go."""
    distances: dict[str, float] = {
        name: math.inf for name in graph.zones
    }
    distances[graph.end.name] = 0.0
    queue: list[tuple[float, str]] = [(0.0, graph.end.name)]

    while queue:
        curr_dist, curr_name = heapq.heappop(queue)
        if curr_dist > distances[curr_name]:
            continue
        curr_zone = graph.zones[curr_name]
        if curr_zone.zone_type == "blocked":
            continue
        step_cost = heuristic_cost(curr_zone)
        for conn in curr_zone.connections:
            prev_zone = conn.other(curr_zone)
            if prev_zone.zone_type == "blocked":
                continue
            new_dist = curr_dist + step_cost
            if new_dist < distances[prev_zone.name]:
                distances[prev_zone.name] = new_dist
                heapq.heappush(queue, (new_dist, prev_zone.name))

    return distances
