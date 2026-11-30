"""Core data models representing\
 map specifications and network graph entities."""

from dataclasses import dataclass, field
import math


@dataclass
class ZoneSpec:
    """Raw parsed specification for a zone.

    Attributes:
        name: Unique identifier for the zone.
        x: Horizontal grid coordinate.
        y: Vertical grid coordinate.
        zone_type: Category of the zone (`"normal"`, `"blocked"`,
            `"restricted"`, or `"priority"`). Defaults to `"normal"`.
        color: Optional color string for rendering. Defaults to `None`.
        max_drones: Maximum simultaneous drone occupancy. Defaults to `1`.
    """

    name: str
    x: int
    y: int
    zone_type: str = "normal"
    color: str | None = None
    max_drones: int = 1


@dataclass
class ConnSpec:
    """Raw parsed specification for a connection between two zones.

    Attributes:
        name1: Name of the first endpoint zone.
        name2: Name of the second endpoint zone.
        max_link_capacity: Maximum drones allowed to traverse the link in a
            single turn. Defaults to `1`.
    """

    name1: str
    name2: str
    max_link_capacity: int = 1


@dataclass
class ParsedMap:
    """Container for parsed map data and validation state.

    Attributes:
        nb_drones: Total number of drones to simulate. Defaults to `0`.
        start_hub: Specification for the starting zone, if parsed.
        end_hub: Specification for the destination zone, if parsed.
        hub: List of intermediate hub specifications.
        connection: List of connection specifications between zones.
        error: Status flag (`0` if valid, `1` if a parsing or validation error
            occurred).
    """

    nb_drones: int = 0
    start_hub: ZoneSpec | None = None
    end_hub: ZoneSpec | None = None
    hub: list[ZoneSpec] = field(default_factory=list)
    connection: list[ConnSpec] = field(default_factory=list)
    error: int = 0


class Zone:
    """Represents a node in the drone network.

    Attributes:
        name: Unique identifier for the zone.
        x: Horizontal grid coordinate.
        y: Vertical grid coordinate.
        zone_type: Category of the zone (`"normal"`, `"blocked"`,
            `"restricted"`, or `"priority"`).
        color: Optional color string for visualization.
        unlimited: Whether the zone allows unlimited simultaneous drones.
        max_drones: Maximum drone capacity (`math.inf` if `unlimited` is True).
        connections: List of `Connection` edges incident to this zone.
    """

    def __init__(self, spec: ZoneSpec, unlimited: bool = False) -> None:
        """Initialize a `Zone` from a `ZoneSpec`.

        Args:
            spec: The parsed specification defining this zone's properties.
            unlimited: If True, sets `max_drones` to `math.inf`. Defaults to
                False.
        """
        self.name: str = spec.name
        self.x: int = spec.x
        self.y: int = spec.y
        self.zone_type: str = spec.zone_type
        self.color: str | None = spec.color
        self.unlimited: bool = unlimited
        self.max_drones: int | float = (
            math.inf if unlimited else spec.max_drones
        )
        self.connections: list["Connection"] = []

    def __repr__(self) -> str:
        """Return a developer-friendly string representation of the zone.

        Returns:
            A string formatted as `Zone('<name>', type=<zone_type>)`.
        """
        return f"Zone({self.name!r}, type={self.zone_type})"


class Connection:
    """Represents a bidirectional edge between two zones.

    Attributes:
        zone_a: The first endpoint `Zone`.
        zone_b: The second endpoint `Zone`.
        max_link_capacity: Maximum drones that can traverse this edge per turn.
    """

    def __init__(
        self, zone_a: Zone, zone_b: Zone, max_link_capacity: int
    ) -> None:
        """Initialize a bidirectional `Connection`.

        Args:
            zone_a: The first endpoint `Zone`.
            zone_b: The second endpoint `Zone`.
            max_link_capacity: Maximum simultaneous traversals allowed per\
 turn.
        """
        self.zone_a: Zone = zone_a
        self.zone_b: Zone = zone_b
        self.max_link_capacity: int = max_link_capacity

    def other(self, zone: Zone) -> Zone:
        """Return the opposite endpoint of the connection.

        Args:
            zone: One of the two endpoint zones of this connection.

        Returns:
            `zone_b` if `zone` is `zone_a`, otherwise `zone_a`.
        """
        return self.zone_b if zone is self.zone_a else self.zone_a

    def label(self, origin: Zone) -> str:
        """Return the directional connection name `'<origin>-<dest>'`.

        Args:
            origin: The starting endpoint `Zone` of the traversal.

        Returns:
            A hyphen-separated string from `origin.name` to the opposite zone's
            name.
        """
        dest = self.other(origin)
        return f"{origin.name}-{dest.name}"

    def __repr__(self) -> str:
        """Return a developer-friendly string representation of the connection.

        Returns:
            A string showing endpoints and link capacity.
        """
        return (
            f"Connection({self.zone_a.name}-{self.zone_b.name}, "
            f"cap={self.max_link_capacity})"
        )


class Graph:
    """Graph holding all zones and connections in the drone network.

    Attributes:
        zones: Mapping of zone names to `Zone` instances.
        start: The starting `Zone` where all drones originate.
        end: The target `Zone` where all drones must arrive.
        connections: List of all bidirectional `Connection` edges in the graph.
    """

    def __init__(self) -> None:
        """Initialize an empty `Graph`."""
        self.zones: dict[str, Zone] = {}
        self.start: Zone
        self.end: Zone
        self.connections: list[Connection] = []

    def add_zone(self, spec: ZoneSpec, unlimited: bool = False) -> Zone:
        """Create and register a `Zone` in the graph.

        Args:
            spec: The `ZoneSpec` defining the zone to create.
            unlimited: Whether the zone has unlimited drone capacity. Defaults
                to False.

        Returns:
            The newly created and registered `Zone` instance.
        """
        zone = Zone(spec, unlimited=unlimited)
        self.zones[zone.name] = zone
        return zone

    def add_connection(self, spec: ConnSpec) -> Connection:
        """Create and register a bidirectional `Connection` in the graph.

        Attaches the connection to both endpoint zones' adjacency lists.

        Args:
            spec: The `ConnSpec` defining the endpoints and capacity.

        Returns:
            The newly created and registered `Connection` instance.
        """
        conn = Connection(
            self.zones[spec.name1],
            self.zones[spec.name2],
            spec.max_link_capacity,
        )
        self.connections.append(conn)
        conn.zone_a.connections.append(conn)
        conn.zone_b.connections.append(conn)
        return conn
