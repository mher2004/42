"""Space-time A* fleet scheduler for collision-free drone routing."""

from collections import defaultdict
from dataclasses import dataclass
import heapq
import math
from src.model.graph import compute_distances_to_end, heuristic_cost, move_cost
from src.model.models import Connection, Graph, Zone


@dataclass
class DroneAction:
    """Represents a single drone's movement or transit state on a specific\
 turn.

    Attributes:
        turn: The 1-indexed simulation turn in which this action occurs.
        drone_id: The 1-indexed identifier of the drone performing the action.
        label: The output token label (destination zone name or link name).
        zone: The target `Zone` associated with this movement.
        in_transit: Whether the drone is mid-flight entering a restricted zone
            (True on the first turn of a 2-turn move). Defaults to False.
    """

    turn: int
    drone_id: int
    label: str
    zone: Zone
    in_transit: bool = False


class FleetScheduler:
    """Schedules collision-free, capacity-aware routes for all drones.

    Uses prioritized space-time A* search over `(zone_name, turn)` states,
    reserving zone and connection capacities as each drone's path is planned.

    Attributes:
        graph: The network `Graph` containing zones and connections.
        nb_drones: Total number of drones to schedule.
        dist_to_end: Heuristic cost-to-go from every zone to `graph.end`.
        zone_occ: Reservation table mapping `(zone_name, turn)` to occupied
            drone count.
        conn_occ: Reservation table mapping `(edge_frozenset, turn)` to active
            traversals.
    """

    def __init__(self, graph: Graph, nb_drones: int) -> None:
        """Initialize the `FleetScheduler` and precompute heuristic distances.

        Args:
            graph: The network `Graph` to route drones through.
            nb_drones: Total number of drones to schedule.
        """
        self.graph: Graph = graph
        self.nb_drones: int = nb_drones
        self.dist_to_end: dict[str, float] = compute_distances_to_end(graph)
        # zone_occ[(zone_name, turn)] -> number of drones at end of turn
        self.zone_occ: dict[tuple[str, int], int] = defaultdict(int)
        # conn_occ[(frozenset({a, b}), turn)] -> drones traversing during turn
        self.conn_occ: dict[tuple[frozenset[str], int], int] = defaultdict(int)

    def is_solvable(self) -> bool:
        """Check whether at least one valid path exists from start to end.

        Returns:
            True if `graph.end` is reachable from `graph.start`, False
            otherwise.
        """
        return self.dist_to_end[self.graph.start.name] < math.inf

    def _can_enter_zone(self, zone: Zone, turn: int) -> bool:
        """Check whether a zone can accept an additional drone on a given turn.

        Args:
            zone: The target `Zone` to check.
            turn: The simulation turn at which the drone would occupy the zone.

        Returns:
            True if the zone is not blocked and has available capacity on
            `turn`, False otherwise.
        """
        if zone.zone_type == "blocked":
            return False
        if zone.unlimited:
            return True
        return self.zone_occ[(zone.name, turn)] < zone.max_drones

    def _can_use_conn(self, conn: Connection, turn: int) -> bool:
        """Check whether a connection has remaining capacity on a given turn.

        Args:
            conn: The `Connection` edge to check.
            turn: The simulation turn on which traversal begins.

        Returns:
            True if current usage on `turn` is below `conn.max_link_capacity`,
            False otherwise.
        """
        key = (frozenset({conn.zone_a.name, conn.zone_b.name}), turn)
        return self.conn_occ[key] < conn.max_link_capacity

    def _plan_single_drone(
        self, drone_id: int, max_turns: int
    ) -> list[DroneAction]:
        """Find a minimum-turn conflict-free path in `(zone, turn)` state \
space.

        Runs space-time A* for a single drone and commits its zone and link
        reservations to `self.zone_occ` and `self.conn_occ`.

        Args:
            drone_id: The 1-indexed identifier of the drone being planned.
            max_turns: Upper turn limit before aborting the search.

        Returns:
            An ordered list of `DroneAction` objects for this drone from start
            to end.

        Raises:
            RuntimeError: If no valid conflict-free route can be found within
                `max_turns`.
        """
        start_name = self.graph.start.name
        end_name = self.graph.end.name

        # State: (zone_name, turn)
        start_state = (start_name, 0)
        # Priority queue: (f_score, g_score, wait_penalty, zone_name, turn)
        open_set: list[tuple[float, int, float, str, int]] = [
            (self.dist_to_end[start_name], 0, 0.0, start_name, 0)
        ]
        best_cost: dict[tuple[str, int], float] = {start_state: 0.0}
        # parent[(zone, turn)] = (prev_zone, prev_turn, action_list)
        parent: dict[
            tuple[str, int],
            tuple[tuple[str, int], list[DroneAction]],
        ] = {}

        goal_state: tuple[str, int] | None = None

        while open_set:
            f_val, turn, path_cost, curr_name, _ = heapq.heappop(open_set)
            state = (curr_name, turn)

            if path_cost > best_cost.get(state, math.inf):
                continue

            if curr_name == end_name:
                goal_state = state
                break

            if turn >= max_turns:
                continue

            curr_zone = self.graph.zones[curr_name]

            # Option 1: Move to an adjacent zone
            for conn in curr_zone.connections:
                nxt_zone = conn.other(curr_zone)
                if nxt_zone.zone_type == "blocked":
                    continue

                cost = move_cost(nxt_zone)
                next_turn = turn + cost
                if next_turn > max_turns:
                    continue

                # Check connection capacity on departure turn
                if not self._can_use_conn(conn, turn + 1):
                    continue

                # Check destination zone capacity on arrival turn
                if not self._can_enter_zone(nxt_zone, next_turn):
                    continue

                # Congestion tie-breaker: slightly prefer less crowded zones
                congestion = 0.0
                if not nxt_zone.unlimited:
                    congestion = 0.01 * (
                        self.zone_occ[(nxt_zone.name, next_turn)]
                        / nxt_zone.max_drones
                    )

                new_cost = path_cost + heuristic_cost(nxt_zone) + congestion
                nxt_state = (nxt_zone.name, next_turn)

                if new_cost < best_cost.get(nxt_state, math.inf):
                    best_cost[nxt_state] = new_cost
                    if cost == 2:
                        actions = [
                            DroneAction(
                                turn=turn + 1,
                                drone_id=drone_id,
                                label=conn.label(curr_zone),
                                zone=nxt_zone,
                                in_transit=True,
                            ),
                            DroneAction(
                                turn=turn + 2,
                                drone_id=drone_id,
                                label=nxt_zone.name,
                                zone=nxt_zone,
                                in_transit=False,
                            ),
                        ]
                    else:
                        actions = [
                            DroneAction(
                                turn=turn + 1,
                                drone_id=drone_id,
                                label=nxt_zone.name,
                                zone=nxt_zone,
                                in_transit=False,
                            )
                        ]
                    parent[nxt_state] = (state, actions)
                    h_val = self.dist_to_end[nxt_zone.name]
                    heapq.heappush(
                        open_set,
                        (
                            next_turn + h_val + congestion,
                            next_turn,
                            new_cost,
                            nxt_zone.name,
                            next_turn,
                        ),
                    )

            # Option 2: Wait in current zone for 1 turn
            wait_turn = turn + 1
            if self._can_enter_zone(curr_zone, wait_turn):
                # Waiting at start costs slightly less than blocking mid-map
                wait_step = 1.001 if curr_name == start_name else 1.005
                new_cost = path_cost + wait_step
                wait_state = (curr_name, wait_turn)
                if new_cost < best_cost.get(wait_state, math.inf):
                    best_cost[wait_state] = new_cost
                    parent[wait_state] = (state, [])
                    h_val = self.dist_to_end[curr_name]
                    heapq.heappush(
                        open_set,
                        (
                            wait_turn + h_val,
                            wait_turn,
                            new_cost,
                            curr_name,
                            wait_turn,
                        ),
                    )

        if goal_state is None:
            raise RuntimeError(
                f"Could not schedule drone D{drone_id} "
                f"within {max_turns} turns"
            )

        # Reconstruct path and commit reservations
        all_actions: list[DroneAction] = []
        curr = goal_state
        while curr != start_state:
            prev_state, actions = parent[curr]
            prev_zone_name, prev_turn = prev_state
            curr_zone_name, curr_turn = curr

            if not actions:
                # Drone waited in prev_zone_name during curr_turn
                if not self.graph.zones[prev_zone_name].unlimited:
                    self.zone_occ[(prev_zone_name, curr_turn)] += 1
            else:
                # Reserve connection on departure turn
                edge_key = (
                    frozenset({prev_zone_name, curr_zone_name}),
                    prev_turn + 1,
                )
                self.conn_occ[edge_key] += 1
                # Reserve destination zone on arrival turn
                if not self.graph.zones[curr_zone_name].unlimited:
                    self.zone_occ[(curr_zone_name, curr_turn)] += 1
                all_actions.extend(reversed(actions))

            curr = prev_state

        all_actions.reverse()
        return all_actions

    def schedule_all(self) -> list[list[DroneAction]]:
        """Schedule all drones sequentially and return actions grouped by turn.

        Returns:
            A list of turn lists, where each inner list contains `DroneAction`
            objects sorted by `drone_id` for that turn.

        Raises:
            ValueError: If no path exists between `graph.start` and\
 `graph.end`.
            RuntimeError: If any individual drone cannot be scheduled within\
 the
                calculated turn horizon.
        """
        if not self.is_solvable():
            raise ValueError("Map is unsolvable: no path from start to end.")

        base_dist = int(self.dist_to_end[self.graph.start.name]) + 2
        max_turns = base_dist * (self.nb_drones + 2) + len(self.graph.zones)*4

        by_turn: dict[int, list[DroneAction]] = defaultdict(list)
        for drone_id in range(1, self.nb_drones + 1):
            actions = self._plan_single_drone(drone_id, max_turns)
            for act in actions:
                by_turn[act.turn].append(act)

        if not by_turn:
            return []

        max_used_turn = max(by_turn.keys())
        return [
            sorted(by_turn[t], key=lambda a: a.drone_id)
            for t in range(1, max_used_turn + 1)
            if by_turn[t]
        ]


def format_output(turns: list[list[DroneAction]]) -> list[str]:
    """Format scheduled drone actions into subject-compliant output lines.

    Args:
        turns: A list of turn-by-turn lists of `DroneAction` objects.

    Returns:
        A list of formatted strings (one per turn), with space-separated
        tokens formatted as `'D<drone_id>-<label>'`.
    """
    lines: list[str] = []
    for turn_actions in turns:
        tokens = [f"D{act.drone_id}-{act.label}" for act in turn_actions]
        lines.append(" ".join(tokens))
    return lines
