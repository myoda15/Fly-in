"""Reading a map file and turning it into a Graph."""

import re

from flyin.errors import ParseError
from flyin.graph import Connection, Graph, Zone, ZoneType

ZONE_TAGS = {"zone", "color", "max_drones"}
LINK_TAGS = {"max_link_capacity"}


class MapParser:
    """Reads a map file line by line and builds the Graph.

    Each check raises ValueError with the cause of the problem, and
    parse() turns it into a ParseError that also gives the line.

    Attributes:
        nb_drones: Number of drones (0 until the first line is read).
        zones: Zones read so far, by name.
        links: Connections read so far, by pair of zone names.
        start: The start hub, once read.
        end: The end hub, once read.
    """

    def __init__(self) -> None:
        """Start with an empty map."""
        self.nb_drones = 0
        self.zones: dict[str, Zone] = {}
        self.links: dict[frozenset[str], Connection] = {}
        self.start: Zone | None = None
        self.end: Zone | None = None

    def parse(self, path: str) -> Graph:
        """Read a map file.

        Args:
            path: Path of the map file.

        Returns:
            The graph described by the file.

        Raises:
            ParseError: If the file cannot be read or is not valid.
        """
        try:
            with open(path, encoding="utf-8") as file:
                lines = file.read().splitlines()
        except OSError as error:
            raise ParseError(f"cannot open '{path}': {error.strerror}")
        except UnicodeDecodeError:
            raise ParseError(f"'{path}' is not a text file")
        for number, line in enumerate(lines, start=1):
            # A comment starts with '#', at the start of the line or after
            # a space: a '#' inside a word (color=#ff0000) is kept.
            text = re.split(r"(?:^|\s)#", line)[0].strip()
            if not text:
                continue
            try:
                self._read_line(text)
            except ValueError as error:
                raise ParseError(f"line {number}: {error}")
        if self.nb_drones == 0:
            raise ParseError("the map is empty")
        if self.start is None or self.end is None:
            raise ParseError("the map needs one start_hub and one end_hub")
        return Graph(self.nb_drones, self.zones, list(self.links.values()),
                     self.start, self.end)

    def _read_line(self, text: str) -> None:
        """Read one line (comment and blank lines are already removed).

        Args:
            text: The line, without its comment.
        """
        kind, colon, value = text.partition(":")
        kind = kind.strip()
        if not colon:
            raise ValueError("expected '<type>: <value>'")
        if self.nb_drones == 0 and kind != "nb_drones":
            raise ValueError("the first line must be 'nb_drones: <number>'")
        if kind == "nb_drones":
            if self.nb_drones != 0:
                raise ValueError("nb_drones is defined twice")
            self.nb_drones = self._positive(value.strip(), "nb_drones")
        elif kind in ("start_hub", "end_hub", "hub"):
            self._read_zone(kind, value)
        elif kind == "connection":
            self._read_connection(value)
        else:
            raise ValueError(f"unknown line type '{kind}'")

    def _read_zone(self, kind: str, value: str) -> None:
        """Read a 'start_hub:', 'end_hub:' or 'hub:' line.

        Args:
            kind: start_hub, end_hub or hub.
            value: The rest of the line: '<name> <x> <y> [metadata]'.
        """
        text, tags = self._split_tags(value, ZONE_TAGS)
        words = text.split()
        if len(words) != 3:
            raise ValueError(f"expected '{kind}: <name> <x> <y> [metadata]'")
        name, x, y = words
        if "-" in name:
            raise ValueError(f"zone name '{name}' must not contain '-'")
        if name in self.zones:
            raise ValueError(f"zone '{name}' is defined twice")
        if kind == "hub":
            max_drones = self._positive(tags.get("max_drones", "1"),
                                        "max_drones")
        else:
            # The start and end hubs hold every drone: a max_drones given
            # to them is ignored, as the subject says.
            max_drones = self.nb_drones
        zone = Zone(name, self._integer(x, "x"), self._integer(y, "y"),
                    self._zone_type(tags.get("zone", "normal")),
                    tags.get("color"), max_drones)
        if kind == "start_hub":
            if self.start is not None:
                raise ValueError("there must be only one start_hub")
            self.start = zone
        if kind == "end_hub":
            if self.end is not None:
                raise ValueError("there must be only one end_hub")
            self.end = zone
        self.zones[name] = zone

    def _read_connection(self, value: str) -> None:
        """Read a 'connection:' line.

        Args:
            value: The rest of the line: '<zone1>-<zone2> [metadata]'.
        """
        text, tags = self._split_tags(value, LINK_TAGS)
        names = text.strip().split("-")
        if len(text.split()) != 1 or len(names) != 2 or "" in names:
            raise ValueError("expected 'connection: <zone1>-<zone2>'")
        for name in names:
            if name not in self.zones:
                raise ValueError(f"unknown zone '{name}' (a zone must be "
                                 "defined before its connections)")
        if names[0] == names[1]:
            raise ValueError("a zone cannot be connected to itself")
        pair = frozenset(names)
        if pair in self.links:
            raise ValueError(f"connection {text.strip()} is defined twice")
        capacity = self._positive(tags.get("max_link_capacity", "1"),
                                  "max_link_capacity")
        self.links[pair] = Connection(self.zones[names[0]],
                                      self.zones[names[1]], capacity)

    @staticmethod
    def _split_tags(value: str,
                    allowed: set[str]) -> tuple[str, dict[str, str]]:
        """Split '<text> [key=value ...]' into the text and the tags.

        Args:
            value: Text that may end with a metadata block.
            allowed: Tag names accepted on this kind of line.

        Returns:
            The text before the block, and the tags it contains.
        """
        text, bracket, block = value.partition("[")
        if not bracket:
            return text, {}
        if not block.endswith("]") or "[" in block or "]" in block[:-1]:
            raise ValueError("metadata must be one [...] block at the end")
        tags: dict[str, str] = {}
        for tag in block[:-1].split():
            key, equal, data = tag.partition("=")
            if not key or not equal or not data:
                raise ValueError(f"metadata '{tag}' must look like key=value")
            if key not in allowed:
                raise ValueError(f"unknown metadata '{key}'")
            if key in tags:
                raise ValueError(f"metadata '{key}' is given twice")
            tags[key] = data
        return text, tags

    @staticmethod
    def _zone_type(text: str) -> ZoneType:
        """Convert a zone type name.

        Args:
            text: normal, blocked, restricted or priority.

        Returns:
            The matching ZoneType.
        """
        try:
            return ZoneType(text)
        except ValueError:
            raise ValueError(f"invalid zone type '{text}' (expected normal,"
                             " blocked, restricted or priority)")

    @staticmethod
    def _integer(text: str, what: str) -> int:
        """Convert a whole number.

        Args:
            text: The number as written in the file.
            what: Name of the value, for the error message.

        Returns:
            The number.
        """
        try:
            return int(text)
        except ValueError:
            raise ValueError(f"{what} must be an integer, not '{text}'")

    @staticmethod
    def _positive(text: str, what: str) -> int:
        """Convert a whole number that must be 1 or more.

        Args:
            text: The number as written in the file.
            what: Name of the value, for the error message.

        Returns:
            The number.
        """
        number = MapParser._integer(text, what)
        if number < 1:
            raise ValueError(f"{what} must be a positive integer, "
                             f"not '{text}'")
        return number
