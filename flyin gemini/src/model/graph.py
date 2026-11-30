"""Graph construction and pathfinding heuristic utilities."""

import heapq
import math
from src.model.models import ParsedMap, Graph, Zone


def build_graph(parsed: ParsedMap) -> Graph:
    """Construct a `Graph` instance from a validated `ParsedMap`.

    Start and end hubs are configured with unlimited drone capacity, while
    intermediate hubs adhere to their specified `max_drones` limits.

    Args:
        parsed: The validated `ParsedMap` containing zone and connection specs.

    Returns:
        A fully populated `Graph` instance with `start` and `end` attributes
        assigned.
    """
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
    """Return the simulation turn cost required to enter a zone.

    Args:
        zone: The destination `Zone` being entered.

    Returns:
        `2` if the zone is `"restricted"`, otherwise `1`.
    """
    return 2 if zone.zone_type == "restricted" else 1


def heuristic_cost(zone: Zone) -> float:
    """Return routing weight favoring priority zones over normal zones.

    Args:
        zone: The destination `Zone` being evaluated.

    Returns:
        `2.0` for `"restricted"` zones, `0.999` for `"priority"` zones, and
        `1.0` for `"normal"` zones.
    """
    if zone.zone_type == "restricted":
        return 2.0
    if zone.zone_type == "priority":
        return 0.999
    return 1.0


def compute_distances_to_end(graph: Graph) -> dict[str, float]:
    """Run reverse Dijkstra from `graph.end` to compute weighted cost-to-go.

    Blocked zones are excluded from traversal and remain at `math.inf`.

    Args:
        graph: The network `Graph` to analyze.

    Returns:
        A dictionary mapping each zone name to its minimum heuristic cost to
        reach `graph.end` (`math.inf` if unreachable).
    """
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
