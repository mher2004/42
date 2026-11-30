*This project has been created as part of the 42 curriculum by mmkrtchy.*

# Fly-in

## Description

**Fly-in** is an autonomous drone fleet routing and scheduling engine written in Python 3.10+. Given a network of interconnected zones (hubs) with heterogeneous movement costs, zone occupancy limits (`max_drones`), and link bandwidth constraints (`max_link_capacity`), the system computes collision-free, turn-by-turn trajectories to route every drone from `start_hub` to `end_hub` in as few simulation turns as possible.

### Key Features

* **Strict Map Parser & Validator**: Parses `.txt` network definitions, validates syntax line-by-line with descriptive error reporting, enforces graph invariants (unique zone names, valid metadata, no duplicate edges, unlimited capacity at `start_hub` and `end_hub`), and detects disconnected/unsolvable graphs before simulation begins.
* **Cooperative Space-Time Pathfinding**: Uses a time-expanded $A^*$ reservation scheduler (`FleetScheduler`) to plan conflict-free routes across parallel paths while respecting simultaneous movement, same-turn capacity release, priority zone preferences, and multi-turn transit across `restricted` zones.
* **Dual Visual Representation**: Provides both a color-coded terminal table (`rich`) and an interactive 2D animated graph (`matplotlib`) showing zone topologies, capacities, and real-time drone positions across every turn.
* **Strict Static Typing & Code Quality**: Fully object-oriented design adhering to `flake8` and `mypy --strict` without using external graph libraries.

---

## Instructions

### Prerequisites

* Python **3.10** or later
* `pip` (inside a virtual environment recommended)

### Installation

1. Clone the repository and enter the project directory:
   ```bash
   git clone <your-repository-url>
   cd fly-in
   ```
2. Create and activate a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Install project dependencies (`rich`, `matplotlib`, `flake8`, `mypy`):
   ```bash
   make install
   ```

### Execution

* **Run with the default map (`maps/easy/01_linear_path.txt`):**
  ```bash
  make run
  ```
* **Run with a custom map path:**
  ```bash
  make run MAP=maps/hard/02_capacity_hell.txt
  ```
* **Run with visual output (Rich terminal summary + Matplotlib animation):**
  ```bash
  make run MAP=maps/hard/02_capacity_hell.txt VISUAL=1
  ```
* **Run directly via Python:**
  ```bash
  python3 main.py maps/medium/03_priority_puzzle.txt --visual
  ```

### Additional Makefile Rules

* `make debug MAP=<path>`: Launch the simulation inside Python's built-in debugger (`pdb`).
* `make lint`: Run `flake8` and `mypy` with mandatory type-checking flags.
* `make lint-strict`: Run `flake8` and `mypy --strict`.
* `make clean`: Remove `__pycache__`, `.mypy_cache`, and `.pytest_cache`.

---

## Algorithm Choices & Implementation Strategy

### 1. Graph Modeling & Heuristic Precomputation (`src/model/graph.py`)
* No third-party graph libraries (`networkx`, `graphlib`, etc.) are used; `Graph`, `Zone`, and `Connection` are implemented from scratch using object-oriented principles.
* Before routing any drones, a reverse Dijkstra pass (`compute_distances_to_end`) runs from `end_hub` to compute exact weighted remaining distances to the goal for every reachable node:
  * `normal` zones incur a cost of `1.0`.
  * `priority` zones incur a cost of `0.999` so pathfinding naturally favors priority corridors without distorting true integer turn counts.
  * `restricted` zones incur a cost of `2.0`.
  * `blocked` zones are excluded from traversal.
* If `start_hub` has an infinite distance after reverse Dijkstra, the map is immediately flagged as unsolvable.

### 2. Space-Time Reservation $A^*$ (`src/simulation/scheduler.py`)
* Rather than computing static shortest paths that collide at bottlenecks, `FleetScheduler` plans each drone sequentially in a 2D state space of `(zone_name, turn)` guided by the admissible reverse-Dijkstra heuristic.
* **Reservation Tables**:
  * `zone_occ[(zone_name, turn)]` tracks the number of drones occupying a zone at the **end** of `turn` (enforcing `max_drones`).
  * `conn_occ[(edge, turn)]` tracks simultaneous traversals across a connection during `turn` (enforcing `max_link_capacity`).
* **Simultaneous Turn Mechanics**:
  * Because `zone_occ` records end-of-turn occupancy, a drone departing zone `A` on turn $T$ frees its slot in `A` on turn $T$, allowing a trailing drone to step into `A` on that exact same turn.
  * Entering a `restricted` zone on turn $T$ reserves the connection during turn $T$ (`D<id>-<origin>-<dest>`) and the destination zone at the end of turn $T+1$ (`D<id>-<dest>`), immediately freeing the connection on turn $T+1$ for the next drone.
* **Load Balancing & Strategic Waiting**:
  * A small congestion penalty proportional to current zone occupancy encourages drones to split across parallel paths rather than queuing behind a single narrow bottleneck.
  * When all outgoing edges or neighbor zones are saturated, drones can execute a 1-turn wait action in place (preferring waiting at `start_hub` over blocking intermediate hubs).

### 3. Complexity Analysis
Let $V$ be the number of zones, $E$ the number of connections, $D$ the number of drones, and $T_{\max}$ the scheduling horizon:
* **Reverse Dijkstra Precomputation**: $\mathcal{O}((V + E) \log V)$ time and $\mathcal{O}(V)$ space, executed once per map.
* **Per-Drone Space-Time $A^*$**: $\mathcal{O}(V \cdot T_{\max} \log(V \cdot T_{\max}) + E \cdot T_{\max})$ worst-case time per drone, and $\mathcal{O}(D \cdot V \cdot T_{\max})$ overall across the fleet.
* **Memory Usage**: Reservation dictionaries store only occupied `(zone, turn)` and `(edge, turn)` tuples, keeping memory usage $\mathcal{O}(D \cdot T_{\max})$.

---

## Visual Representation

Passing `--visual` (or `VISUAL=1` via `make run`) activates `src/display/visualizer.py`, which enhances debugging and comprehension through two views:

1. **Color-Coded Terminal Table (`rich`)**: Displays every turn's movement tokens (`D<id>-<zone>` or `D<id>-<connection>`) styled using the destination zone's parsed `color` metadata, making it easy to verify formatting and track individual drones across turns.
2. **Interactive 2D Network Animation (`matplotlib`)**: Plots every hub at its `(x, y)` coordinates with zone colors, capacity annotations (`max:<N>` and `cap:<N>`), special borders for `start_hub`, `end_hub`, and `restricted` zones, and animates drone markers turn-by-turn—including mid-edge positions while drones traverse `restricted` connections.

---

## Example Input & Output

### Input (`maps/easy/01_linear_path.txt`)
```text
nb_drones: 2

start_hub: start 0 0 [color=green]
hub: waypoint1 1 0 [color=blue]
hub: waypoint2 2 0 [color=blue]
end_hub: goal 3 0 [color=yellow]

connection: start-waypoint1
connection: waypoint1-waypoint2
connection: waypoint2-goal
```

### Output
```text
D1-waypoint1
D1-waypoint2 D2-waypoint1
D1-goal D2-waypoint2
D2-goal
```

---

## Resources

* **Pathfinding & Multi-Agent Path Finding (MAPF)**:
  * Hart, P. E., Nilsson, N. J., & Raphael, B. (1968). *A Formal Basis for the Heuristic Determination of Minimum Cost Paths* ($A^*$ Search).
  * Silver, D. (2005). *Cooperative Pathfinding* (Space-Time $A^*$ & Reservation Tables).
* **Python Documentation & Tooling**:
  * [Python `heapq` & `dataclasses` Standard Library Documentation](https://docs.python.org/3/library/)
  * [Rich Terminal Formatting Documentation](https://rich.readthedocs.io/)
  * [Matplotlib Animation API (`FuncAnimation`)](https://matplotlib.org/stable/api/animation_api.html)
  * [Mypy Static Type Checker Documentation](https://mypy.readthedocs.io/)
* **AI Usage Disclosure**:
  * AI assistance was used during development for architectural brainstorming on multi-agent space-time reservation scheduling, debugging edge cases in strict `mypy` type annotations, structuring the `Makefile` conditional flags, and drafting documentation. All core graph structures, parser rules, scheduling logic, and visual rendering code were reviewed, tested against the subject benchmark maps, and verified manually.