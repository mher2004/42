"""Parser and validator for raw drone map configuration files."""

from src.model.models import ZoneSpec, ConnSpec, ParsedMap


def parse_positive_int(raw: str, field_name: str) -> int:
    """Parse a strictly positive integer (> 0) from a raw string.

    Args:
        raw: The raw string value to parse.
        field_name: The name of the field being parsed, used in error messages.

    Returns:
        The parsed positive integer.

    Raises:
        ValueError: If `raw` is not a valid integer or is less than or equal
            to zero.
    """
    try:
        value = int(raw.strip())
    except ValueError as err:
        raise ValueError(
            f"{field_name} must be an integer, got {raw!r}"
        ) from err
    if value <= 0:
        raise ValueError(f"{field_name} must be positive, got {value}")
    return value


def parse_int(raw: str, field_name: str) -> int:
    """Parse an integer from a raw string.

    Args:
        raw: The raw string value to parse.
        field_name: The name of the field being parsed, used in error messages.

    Returns:
        The parsed integer.

    Raises:
        ValueError: If `raw` cannot be converted to an integer.
    """
    try:
        return int(raw.strip())
    except ValueError as err:
        raise ValueError(
            f"{field_name} must be an integer, got {raw!r}"
        ) from err


def zone_maker(specs: str) -> ZoneSpec:
    """Parse a zone definition string into a `ZoneSpec` object.

    Expected format: `<name> <x> <y> [color=<c> zone=<z> max_drones=<n>]`

    Args:
        specs: The raw specification substring following the hub prefix.

    Returns:
        A populated `ZoneSpec` instance.

    Raises:
        ValueError: If the specification format, zone name, coordinates, zone
            type, or optional bracketed parameters are invalid.
    """
    valid_zone_types = {"normal", "blocked", "restricted", "priority"}
    parts = specs.strip().split()
    if len(parts) < 3:
        raise ValueError("Wrong hub data insertion format")
    name = parts[0]
    if "-" in name:
        raise ValueError(f"Zone name '{name}' must not contain dashes")
    x = parse_int(parts[1], "x coordinate")
    y = parse_int(parts[2], "y coordinate")
    zone = "normal"
    max_drones = 1
    color: str | None = None

    if len(parts) >= 4:
        other = parts[3:]
        if not other[0].startswith("[") or not other[-1].endswith("]"):
            raise ValueError("Wrong hub data insertion format")
        other[0] = other[0][1:]
        other[-1] = other[-1][:-1]
        for item in other:
            if not item:
                continue
            if "=" not in item:
                raise ValueError("Wrong format for option list")
            key, val = item.split("=", 1)
            if not val:
                raise ValueError(f"Empty value for option '{key}'")
            if key == "color":
                color = val
            elif key == "zone":
                zone = val
            elif key == "max_drones":
                max_drones = parse_positive_int(val, "max_drones")
            else:
                raise ValueError(f"Unknown option '{key}'")

    if zone not in valid_zone_types:
        raise ValueError(f"Invalid zone type: {zone!r}")

    return ZoneSpec(name, x, y, zone, color, max_drones)


def connection_maker(specs: str) -> ConnSpec:
    """Parse a connection definition string into a `ConnSpec` object.

    Expected format: `<zone1>-<zone2> [max_link_capacity=<n>]`

    Args:
        specs: The raw specification substring following `connection:`.

    Returns:
        A populated `ConnSpec` instance.

    Raises:
        ValueError: If the endpoint names are malformed, identical, or if
            optional link capacity metadata is invalid.
    """
    parts = specs.strip().split()
    if len(parts) not in (1, 2):
        raise ValueError("Wrong connection data insertion format")
    names = parts[0].split("-")
    if len(names) != 2 or not names[0] or not names[1]:
        raise ValueError("Wrong connection data insertion format")
    if names[0] == names[1]:
        raise ValueError("Wrong connection data insertion same name")

    capacity = 1
    if len(parts) == 2:
        meta = parts[1]
        if not meta.startswith("[") or not meta.endswith("]"):
            raise ValueError("Wrong connection data insertion format")
        inner = meta[1:-1]
        if "=" not in inner:
            raise ValueError("Wrong connection data insertion format")
        key, val = inner.split("=", 1)
        if key != "max_link_capacity":
            raise ValueError("Wrong connection data insertion format")
        capacity = parse_positive_int(val, "max_link_capacity")

    return ConnSpec(names[0], names[1], capacity)


def validate_structure(metadata: ParsedMap) -> None:
    """Validate structural integrity of a `ParsedMap`.

    Ensures both `start_hub` and `end_hub` are present and that all zone names
    across the map are unique.

    Args:
        metadata: The `ParsedMap` container to validate.

    Raises:
        ValueError: If `start_hub` or `end_hub` is missing, or if duplicate
            zone names exist.
    """
    if metadata.start_hub is None:
        raise ValueError("Missing start_hub definition")
    if metadata.end_hub is None:
        raise ValueError("Missing end_hub definition")

    all_zones = [metadata.start_hub, metadata.end_hub, *metadata.hub]
    names = [z.name for z in all_zones]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate zone name detected")


def parse_metadata(raw: str) -> ParsedMap:
    """Parse raw map file text into a validated `ParsedMap` object.

    Strips comments and blank lines, parses drone count, hubs, and
    connections, and validates overall map structure. Any validation errors are
    printed to stdout and flagged via `metadata.error = 1`.

    Args:
        raw: The complete raw text content of a map file.

    Returns:
        A `ParsedMap` object containing the parsed entities and an `error` flag
        (`0` on success, `1` on failure).
    """
    metadata = ParsedMap()
    cleaned_lines: list[tuple[int, str]] = []
    for idx, line in enumerate(raw.splitlines(), start=1):
        no_comment = line.split("#", 1)[0].strip()
        if no_comment:
            cleaned_lines.append((idx, no_comment))

    try:
        if len(cleaned_lines) < 3:
            raise ValueError("Not enough information for the graph")

        line_no, first = cleaned_lines[0]
        if not first.startswith("nb_drones:"):
            raise ValueError(
                f"Line {line_no}: Error of nb_drones data input format"
            )
        metadata.nb_drones = parse_positive_int(
            first.split(":", 1)[1], "nb_drones"
        )

        defined_zones: set[str] = set()
        seen_edges: set[frozenset[str]] = set()

        for line_no, content in cleaned_lines[1:]:
            if content.startswith("start_hub:"):
                if metadata.start_hub is not None:
                    raise ValueError(
                        f"Line {line_no}: Multiple start_hub definitions"
                    )
                try:
                    zone = zone_maker(content.split(":", 1)[1])
                except ValueError as err:
                    raise ValueError(f"Line {line_no}: {err}") from err
                if zone.name in defined_zones:
                    raise ValueError(
                        f"Line {line_no}: Duplicate zone name '{zone.name}'"
                    )
                defined_zones.add(zone.name)
                metadata.start_hub = zone

            elif content.startswith("end_hub:"):
                if metadata.end_hub is not None:
                    raise ValueError(
                        f"Line {line_no}: Multiple end_hub definitions"
                    )
                try:
                    zone = zone_maker(content.split(":", 1)[1])
                except ValueError as err:
                    raise ValueError(f"Line {line_no}: {err}") from err
                if zone.name in defined_zones:
                    raise ValueError(
                        f"Line {line_no}: Duplicate zone name '{zone.name}'"
                    )
                defined_zones.add(zone.name)
                metadata.end_hub = zone

            elif content.startswith("hub:"):
                try:
                    zone = zone_maker(content.split(":", 1)[1])
                except ValueError as err:
                    raise ValueError(f"Line {line_no}: {err}") from err
                if zone.name in defined_zones:
                    raise ValueError(
                        f"Line {line_no}: Duplicate zone name '{zone.name}'"
                    )
                defined_zones.add(zone.name)
                metadata.hub.append(zone)

            elif content.startswith("connection:"):
                try:
                    conn = connection_maker(content.split(":", 1)[1])
                except ValueError as err:
                    raise ValueError(f"Line {line_no}: {err}") from err
                if (
                    conn.name1 not in defined_zones
                    or conn.name2 not in defined_zones
                ):
                    raise ValueError(
                        f"Line {line_no}: Connection references undefined "
                        f"or not-yet-defined zone: {conn.name1}-{conn.name2}"
                    )
                edge = frozenset({conn.name1, conn.name2})
                if edge in seen_edges:
                    raise ValueError(
                        f"Line {line_no}: Duplicate connection: "
                        f"{conn.name1}-{conn.name2}"
                    )
                seen_edges.add(edge)
                metadata.connection.append(conn)

            else:
                raise ValueError(f"Line {line_no}: Wrong data input format")

        validate_structure(metadata)
    except ValueError as error:
        print(f"Error: {error}")
        metadata.error = 1
    return metadata
