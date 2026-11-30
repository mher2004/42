import sys
from src.display.visualizer import render_simulation_summary
from src.model.graph import build_graph
from src.parser.map_parser import parse_metadata
from src.simulation.scheduler import FleetScheduler, format_output


def main() -> int:
    """Entry point for the Fly-in drone routing simulation."""
    if len(sys.argv) < 2:
        print("Usage: python3 main.py <map_file> [--visual]", file=sys.stderr)
        return 1

    map_path = sys.argv[1]
    show_visual = "--visual" in sys.argv[2:]

    try:
        with open(map_path, "r", encoding="utf-8") as f:
            raw_content = f.read()
    except OSError as err:
        print(f"Error reading map file '{map_path}': {err}", file=sys.stderr)
        return 1

    parsed = parse_metadata(raw_content)
    if parsed.error != 0:
        return 1

    graph = build_graph(parsed)
    scheduler = FleetScheduler(graph, parsed.nb_drones)

    try:
        turns = scheduler.schedule_all()
    except (ValueError, RuntimeError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1

    for line in format_output(turns):
        print(line)

    if show_visual:
        render_simulation_summary(graph, turns, parsed.nb_drones)

    return 0


if __name__ == "__main__":
    sys.exit(main())
