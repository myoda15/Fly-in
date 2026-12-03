"""The graph of the map: zones (nodes) and connections (edges)."""

from enum import Enum


class ZoneType(Enum):
    """The four kinds of zone a map can declare."""

    NORMAL = "normal"
    BLOCKED = "blocked"
    RESTRICTED = "restricted"
    PRIORITY = "priority"


class Zone:
    """A node of the graph: a place where drones can be.

    Attributes:
        name: Unique name of the zone.
        x: Horizontal coordinate.
        y: Vertical coordinate.
        kind: Type of the zone.
        color: Color used on screen, or None.
        max_drones: How many drones the zone can hold at the same time.
    """

    def __init__(self, name: str, x: int, y: int, kind: ZoneType,
                 color: str | None, max_drones: int) -> None:
        """Create a zone.

        Args:
            name: Unique name of the zone.
            x: Horizontal coordinate.
            y: Vertical coordinate.
            kind: Type of the zone.
            color: Color used on screen, or None.
            max_drones: How many drones the zone can hold at once.
        """
        self.name = name
        self.x = x
        self.y = y
        self.kind = kind
        self.color = color
        self.max_drones = max_drones

    @property
    def cost(self) -> int:
        """Number of turns a drone needs to fly into this zone.

        Returns:
            2 for a restricted zone, 1 for any other zone.
        """
        return 2 if self.kind is ZoneType.RESTRICTED else 1


class Connection:
    """An edge of the graph: a two-way link between two zones.

    Attributes:
        first: Zone written before the dash in the map file.
        second: Zone written after the dash.
        capacity: How many drones can take off on it in the same turn.
    """

    def __init__(self, first: Zone, second: Zone, capacity: int) -> None:
        """Create a connection.

        Args:
            first: Zone written before the dash in the map file.
            second: Zone written after the dash.
            capacity: How many drones can take off on it in one turn.
        """
        self.first = first
        self.second = second
        self.capacity = capacity

    @property
    def name(self) -> str:
        """Name of the connection, as written in the map file.

        Returns:
            The text '<first>-<second>'.
        """
        return f"{self.first.name}-{self.second.name}"

    def other_end(self, zone: Zone) -> Zone:
        """Give the zone at the other end of the connection.

        Args:
            zone: One end of the connection.

        Returns:
            The other end.
        """
        return self.second if zone is self.first else self.first


class Graph:
    """The whole map: the drones, the zones and how they are linked.

    Attributes:
        nb_drones: Number of drones to deliver.
        zones: Every zone by name, in the order of the map file.
        connections: Every connection, in the order of the map file.
        start: Zone where every drone begins.
        end: Zone every drone must reach.
        neighbors: Adjacency list: for each zone name, the
            connections that touch that zone.
    """

    def __init__(self, nb_drones: int, zones: dict[str, Zone],
                 connections: list[Connection], start: Zone,
                 end: Zone) -> None:
        """Create the graph and its adjacency list.

        Args:
            nb_drones: Number of drones to deliver.
            zones: Every zone by name.
            connections: Every connection.
            start: Zone where every drone begins.
            end: Zone every drone must reach.
        """
        self.nb_drones = nb_drones
        self.zones = zones
        self.connections = connections
        self.start = start
        self.end = end
        self.neighbors: dict[str, list[Connection]] = {
            name: [] for name in zones
        }
        for link in connections:
            self.neighbors[link.first.name].append(link)
            self.neighbors[link.second.name].append(link)
