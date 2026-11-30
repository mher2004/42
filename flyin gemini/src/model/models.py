from dataclasses import dataclass, field
import math


@dataclass
class ZoneSpec:
    """Raw parsed specification for a zone."""

    name: str
    x: int
    y: int
    zone_type: str = "normal"
    color: str | None = None
    max_drones: int = 1


@dataclass
class ConnSpec:
    """Raw parsed specification for a connection."""

    name1: str
    name2: str
    max_link_capacity: int = 1


@dataclass
class ParsedMap:
    """Container for parsed map data and validation state."""

    nb_drones: int = 0
    start_hub: ZoneSpec | None = None
    end_hub: ZoneSpec | None = None
    hub: list[ZoneSpec] = field(default_factory=list)
    connection: list[ConnSpec] = field(default_factory=list)
    error: int = 0


class Zone:
    """Represents a node in the drone network."""

    def __init__(self, spec: ZoneSpec, unlimited: bool = False) -> None:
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
        return f"Zone({self.name!r}, type={self.zone_type})"


class Connection:
    """Represents a bidirectional edge between two zones."""

    def __init__(
        self, zone_a: Zone, zone_b: Zone, max_link_capacity: int
    ) -> None:
        self.zone_a: Zone = zone_a
        self.zone_b: Zone = zone_b
        self.max_link_capacity: int = max_link_capacity

    def other(self, zone: Zone) -> Zone:
        """Return the opposite endpoint of the connection."""
        return self.zone_b if zone is self.zone_a else self.zone_a

    def label(self, origin: Zone) -> str:
        """Return directional connection name '<origin>-<dest>'."""
        dest = self.other(origin)
        return f"{origin.name}-{dest.name}"

    def __repr__(self) -> str:
        return (
            f"Connection({self.zone_a.name}-{self.zone_b.name}, "
            f"cap={self.max_link_capacity})"
        )


class Graph:
    """Graph holding all zones and connections."""

    def __init__(self) -> None:
        self.zones: dict[str, Zone] = {}
        self.start: Zone
        self.end: Zone
        self.connections: list[Connection] = []

    def add_zone(self, spec: ZoneSpec, unlimited: bool = False) -> Zone:
        """Create and register a Zone in the graph."""
        zone = Zone(spec, unlimited=unlimited)
        self.zones[zone.name] = zone
        return zone

    def add_connection(self, spec: ConnSpec) -> Connection:
        """Create and register a bidirectional Connection."""
        conn = Connection(
            self.zones[spec.name1],
            self.zones[spec.name2],
            spec.max_link_capacity,
        )
        self.connections.append(conn)
        conn.zone_a.connections.append(conn)
        conn.zone_b.connections.append(conn)
        return conn
