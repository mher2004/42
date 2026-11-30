"""Visualization utilities for rendering drone simulation results."""

from typing import Any
from matplotlib.animation import FuncAnimation  # type:ignore[import-untyped]
from matplotlib.colors import is_color_like  # type:ignore[import-untyped]
import matplotlib.pyplot as plt  # type:ignore[import-untyped]
from rich.console import Console
from rich.table import Table
from rich.text import Text
from src.model.models import Graph, Zone
from src.simulation.scheduler import DroneAction


def _resolve_color(raw_color: str | None, fallback: str = "#4a90e2") -> str:
    """Return a valid Matplotlib color string or a safe fallback.

    Args:
        raw_color: The requested color name or hex string, if provided.
        fallback: The default hex color string to use if `raw_color` is None
            or invalid. Defaults to "#4a90e2".

    Returns:
        A validated Matplotlib-compatible color string.
    """
    if raw_color and is_color_like(raw_color):
        return raw_color
    return fallback


def _build_turn_positions(
    graph: Graph, turns: list[list[DroneAction]], nb_drones: int
) -> list[dict[int, tuple[float, float]]]:
    """Compute (x, y) coordinates for every drone from Turn 0 through Turn N.

    Drones in transit between zones are positioned at the midpoint between
    their origin and destination zones.

    Args:
        graph: The network graph containing zones and starting coordinates.
        turns: A list of turn-by-turn lists of scheduled `DroneAction` objects.
        nb_drones: The total number of drones in the simulation.

    Returns:
        A list of frame dictionaries (one per turn, starting at Turn 0), where
        each dictionary maps a 1-indexed `drone_id` to an `(x, y)` coordinate
        tuple.
    """
    start_pos = (float(graph.start.x), float(graph.start.y))
    current_pos: dict[int, tuple[float, float]] = {
        drone_id: start_pos for drone_id in range(1, nb_drones + 1)
    }
    frames: list[dict[int, tuple[float, float]]] = [dict(current_pos)]

    last_zone: dict[int, Zone] = {
        drone_id: graph.start for drone_id in range(1, nb_drones + 1)
    }

    for turn_actions in turns:
        for act in turn_actions:
            if act.in_transit:
                origin = last_zone[act.drone_id]
                dest = act.zone
                mid_x = (origin.x + dest.x) / 2.0
                mid_y = (origin.y + dest.y) / 2.0
                current_pos[act.drone_id] = (mid_x, mid_y)
            else:
                current_pos[act.drone_id] = (
                    float(act.zone.x),
                    float(act.zone.y),
                )
                last_zone[act.drone_id] = act.zone
        frames.append(dict(current_pos))

    return frames


def render_matplotlib_simulation(
    graph: Graph, turns: list[list[DroneAction]], nb_drones: int
) -> None:
    """Open an interactive Matplotlib window animating drone movements.

    Renders the graph topology (zones, capacities, and connections) and\
 animates
    drone positions turn by turn, grouping overlapping drone labels.

    Args:
        graph: The network graph to draw.
        turns: A list of turn-by-turn lists of scheduled `DroneAction` objects.
        nb_drones: The total number of drones in the simulation.
    """
    frames = _build_turn_positions(graph, turns, nb_drones)
    fig, ax = plt.subplots(figsize=(11, 6))
    fig.canvas.manager.set_window_title("Fly-in Drone Simulation")

    # Draw connections
    for conn in graph.connections:
        x_vals = [conn.zone_a.x, conn.zone_b.x]
        y_vals = [conn.zone_a.y, conn.zone_b.y]
        ax.plot(
            x_vals,
            y_vals,
            color="#888888",
            linewidth=1.5 + 0.6 * (conn.max_link_capacity - 1),
            zorder=1,
        )
        if conn.max_link_capacity > 1:
            mx = (conn.zone_a.x + conn.zone_b.x) / 2.0
            my = (conn.zone_a.y + conn.zone_b.y) / 2.0
            ax.text(
                mx,
                my + 0.12,
                f"cap:{conn.max_link_capacity}",
                fontsize=7,
                color="#555555",
                ha="center",
                zorder=2,
            )

    # Draw zones
    for zone in graph.zones.values():
        color = _resolve_color(zone.color)
        edge_color = "black"
        linewidth = 1.5
        if zone is graph.start:
            edge_color = "darkgreen"
            linewidth = 3.0
        elif zone is graph.end:
            edge_color = "gold"
            linewidth = 3.0
        elif zone.zone_type == "restricted":
            edge_color = "crimson"
            linewidth = 2.5
        elif zone.zone_type == "blocked":
            color = "#333333"

        ax.scatter(
            [zone.x],
            [zone.y],
            s=650,
            c=[color],
            edgecolors=edge_color,
            linewidths=linewidth,
            zorder=3,
        )
        cap_tag = "" if zone.unlimited else f" (max:{int(zone.max_drones)})"
        ax.text(
            zone.x,
            zone.y - 0.28,
            f"{zone.name}{cap_tag}",
            fontsize=8,
            ha="center",
            va="top",
            fontweight="bold",
            zorder=4,
        )

    drone_artist = ax.scatter(
        [], [], s=160, c="#111111", marker="D", zorder=5
    )
    drone_labels: list[Any] = []
    title_text = ax.set_title("Turn 0 / " + str(len(turns)))

    all_x = [z.x for z in graph.zones.values()]
    all_y = [z.y for z in graph.zones.values()]
    ax.set_xlim(min(all_x) - 1, max(all_x) + 1)
    ax.set_ylim(min(all_y) - 1, max(all_y) + 1)
    ax.grid(True, linestyle="--", alpha=0.3)

    def update(frame_idx: int) -> list[Any]:
        """Update Matplotlib artists for a specific animation frame.

        Args:
            frame_idx: The index of the current turn frame to render.

        Returns:
            A list of updated Matplotlib Artist objects for rendering.
        """
        for lbl in drone_labels:
            lbl.remove()
        drone_labels.clear()

        positions = frames[frame_idx]
        # Group drone IDs sharing identical coordinates so labels don't overlap
        grouped: dict[tuple[float, float], list[str]] = {}
        for d_id, pos in sorted(positions.items()):
            grouped.setdefault(pos, []).append(f"D{d_id}")

        coords = list(grouped.keys())
        if coords:
            drone_artist.set_offsets(coords)
        for (px, py), ids in grouped.items():
            label_str = ",".join(ids)
            txt = ax.text(
                px,
                py + 0.18,
                label_str,
                fontsize=8,
                color="white",
                bbox=dict(
                    boxstyle="round,pad=0.2",
                    fc="#222222",
                    ec="none",
                    alpha=0.85,
                ),
                ha="center",
                va="bottom",
                zorder=6,
            )
            drone_labels.append(txt)

        title_text.set_text(f"Turn {frame_idx} / {len(turns)}")
        return [drone_artist, title_text, *drone_labels]

    # Keep reference on fig so garbage collection doesn't stop animation
    fig._anim = FuncAnimation(
        fig,
        update,
        frames=len(frames),
        interval=900,
        repeat=True,
        blit=False,
    )
    plt.tight_layout()
    plt.show()


def render_simulation_summary(
    graph: Graph, turns: list[list[DroneAction]], nb_drones: int
) -> None:
    """Display a colored terminal table and launch the Matplotlib animation.

    Args:
        graph: The network graph containing zones and connections.
        turns: A list of turn-by-turn lists of scheduled `DroneAction` objects.
        nb_drones: The total number of drones in the simulation.
    """
    console = Console()
    table = Table(
        title=f"Fly-in Simulation ({nb_drones} drones, {len(turns)} turns)",
        show_lines=True,
    )
    table.add_column("Turn", style="bold cyan", justify="right")
    table.add_column("Movements (Color-Coded by Destination Zone)")

    for idx, actions in enumerate(turns, start=1):
        line = Text()
        for i, act in enumerate(actions):
            if i > 0:
                line.append("  ")
            zone_color = act.zone.color or "white"
            token = f"D{act.drone_id}-{act.label}"
            try:
                line.append(token, style=f"bold {zone_color}")
            except Exception:
                line.append(token, style="bold white")
        table.add_row(str(idx), line)

    console.print(table)
    render_matplotlib_simulation(graph, turns, nb_drones)
