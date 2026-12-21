"""Printing the simulation turn by turn, in the colors of the zones."""

import argparse

from flyin.graph import Graph
from flyin.planner import Move, Planner

# Terminal color code (256-color palette) of each color name.
COLORS = {
    "red": 196, "green": 46, "blue": 33, "yellow": 226, "orange": 208,
    "purple": 129, "cyan": 51, "magenta": 201, "brown": 130, "lime": 118,
    "gold": 220, "black": 240, "white": 255, "gray": 245, "grey": 245,
    "pink": 218, "maroon": 88, "darkred": 124, "violet": 177,
    "crimson": 161, "navy": 18, "teal": 30, "olive": 100, "silver": 250,
    "aqua": 51, "fuchsia": 201, "indigo": 54, "turquoise": 44,
    "salmon": 209, "coral": 203, "beige": 230, "khaki": 186, "tan": 180,
    "lavender": 183, "skyblue": 117, "darkblue": 19, "darkgreen": 22,
    "lightblue": 153, "lightgreen": 120, "chocolate": 166,
}


class Display:
    """Prints the simulation, one line per turn.

    Attributes:
        graph: The map (zone names and colors).
        planner: The planner: its reservation table tells how many
            drones take off on each connection at each turn.
        terminal: True when the output goes to a terminal: colors are
            then added.
        turns: For each turn, the moves made in it: (drone, place).
        where: Where each drone is (updated turn after turn).
    """

    def __init__(self, graph: Graph, plans: list[list[Move]],
                 planner: Planner, terminal: bool) -> None:
        """Sort the moves of every drone by turn.

        Args:
            graph: The map.
            plans: The moves of each drone (see Planner.plan).
            planner: The planner that made the plans.
            terminal: True when the output goes to a terminal.
        """
        self.graph = graph
        self.planner = planner
        self.terminal = terminal
        self.turns: dict[int, list[tuple[int, str]]] = {}
        self.where: dict[int, str] = {}
        for drone, moves in enumerate(plans, start=1):
            self.where[drone] = graph.start.name
            for turn, place in moves:
                self.turns.setdefault(turn, []).append((drone, place))

    def show(self, options: argparse.Namespace) -> None:
        """Print the simulation, one line per turn.

        Without --visual, every line is a turn, exactly the format of
        the subject. With --visual, each turn is followed by the board,
        and a last line gives the total number of turns.

        Args:
            options: The command line options (see main.py).
        """
        last = max(self.turns)
        for turn in range(1, last + 1):
            moves = self.turns.get(turn, [])
            line = " ".join(self._paint(f"D{drone}-{place}", place)
                            for drone, place in moves)
            for drone, place in moves:
                self.where[drone] = place
            if options.visual:
                print(f"Turn {turn}: {line}")
                self._board(turn)
            else:
                print(line)
        if options.visual:
            print(f"{len(self.where)} drones delivered in {last} turns.")

    def _board(self, turn: int) -> None:
        """Print each zone, how full it is and the drones it holds.

        Args:
            turn: The turn just printed.
        """
        inside: dict[str, list[str]] = {}
        for drone, place in self.where.items():
            inside.setdefault(place, []).append(f"D{drone}")
        width = max(len(name) for name in self.graph.zones)
        for name in self.graph.zones:
            drones = inside.pop(name, [])
            if name == self.graph.start.name:
                text = f"{len(drones)} waiting"
            elif name == self.graph.end.name:
                text = f"{len(drones)} delivered"
            else:
                used = self._usage(name, turn)
                text = f"{used}  " + (" ".join(drones) or ".")
            print(f"    {self._paint(name.ljust(width), name)}  {text}")
        for place, drones in inside.items():
            flying = " ".join(drones)
            used = self._usage(place, turn)
            print(f"    {self._paint(place, place)}  {used}  "
                  f"{flying} (in flight)")

    def _usage(self, name: str, turn: int) -> str:
        """Tell how full a zone or a connection is at the end of a turn.

        A zone counts the drones inside it (see 'where'), the start and
        end hubs included. A connection counts the drones that took off
        on it during the turn (reservation table of the planner).

        Args:
            name: A zone name, or a connection written 'a-b' or 'b-a'.
            turn: The turn just printed.

        Returns:
            'used/capacity' (for example '1/2'), or '?' if the name is
            neither a zone nor a connection of the map.
        """
        if name in self.graph.zones:
            used = list(self.where.values()).count(name)
            return f"{used}/{self.graph.zones[name].max_drones}"
        for link in self.graph.connections:
            if {link.first.name, link.second.name} == set(name.split("-")):
                used = self.planner.link_load.get((link.name, turn), 0)
                return f"{used}/{link.capacity}"
        return "?"

    def _paint(self, text: str, place: str) -> str:
        """Color a text like a zone.

        The subject allows any word as a color. A name that is not in
        COLORS (like 'rainbow') still gets a color: the letters of the
        name pick one, so the same name always gives the same color.

        Args:
            text: The text to color.
            place: A zone name, or '<from>-<to>' (colored like <to>).

        Returns:
            The text, wrapped in a terminal color code if the zone has
            a color and the output goes to a terminal.
        """
        zone = self.graph.zones[place.split("-")[-1]]
        if not self.terminal or zone.color is None:
            return text
        name = zone.color.lower()
        code = COLORS.get(name)
        if code is None:
            palette = list(COLORS.values())
            code = palette[sum(map(ord, name)) % len(palette)]
        return f"\033[38;5;{code}m{text}\033[0m"
