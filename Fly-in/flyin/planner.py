"""Route planning: each drone books its route in a reservation table."""

from flyin.errors import NoPathError
from flyin.graph import Connection, Graph, Zone, ZoneType

# A move: (turn, place reached during that turn).
Move = tuple[int, str]


class Step:
    """One cell of the search: a drone is in a zone at the end of a turn.

    Attributes:
        zone: Where the drone is.
        turn: When it is there.
        penalty: Number of non-priority zones entered to get here.
        previous: The step before this one (None at the start).
        link: Connection flown to get here (None if the drone waited).
    """

    def __init__(self, zone: Zone, turn: int, penalty: int,
                 previous: "Step | None", link: Connection | None) -> None:
        """Create a step.

        Args:
            zone: Where the drone is.
            turn: When it is there.
            penalty: Number of non-priority zones entered to get here.
            previous: The step before this one (None at the start).
            link: Connection flown to get here (None if it waited).
        """
        self.zone = zone
        self.turn = turn
        self.penalty = penalty
        self.previous = previous
        self.link = link


class Planner:
    """Plans the routes of the drones, one drone after the other.

    Two tables remember what the drones already planned will do:
    zone_load[(zone, turn)] counts the drones inside a zone at the end
    of a turn, and link_load[(connection, turn)] counts the drones that
    take off on a connection during a turn. Each new drone takes the
    earliest route that keeps every count under its capacity, then
    books that route in the tables.

    Attributes:
        graph: The map.
        zone_load: Drones booked in each zone at each turn.
        link_load: Drones booked on each connection at each turn.
        last_arrival: Turn at which the last planned drone arrives.
    """

    def __init__(self, graph: Graph) -> None:
        """Start with empty reservation tables.

        Args:
            graph: The map.
        """
        self.graph = graph
        self.zone_load: dict[tuple[str, int], int] = {}
        self.link_load: dict[tuple[str, int], int] = {}
        self.last_arrival = 0

    def plan(self) -> list[list[Move]]:
        """Plan the route of every drone.

        Returns:
            The moves of each drone, in order. A move is (turn, place):
            the zone the drone reaches during that turn, or
            '<from>-<to>' when it takes off towards a restricted zone.

        Raises:
            NoPathError: If no route joins the start and the end hub.
        """
        if self.graph.start.kind is ZoneType.BLOCKED:
            raise NoPathError("the start hub is blocked")
        plans: list[list[Move]] = []
        for _ in range(self.graph.nb_drones):
            arrival = self._search()
            self._book(arrival)
            plans.append(self._moves(arrival))
        return plans

    def _search(self) -> Step:
        """Find the earliest arrival of one drone at the end hub.

        best[turn][zone] is the best step found that puts the drone in
        that zone at that turn. Turns are filled in increasing order,
        so the first turn that contains the end hub is the earliest
        possible arrival.

        A drone cannot arrive before the p  revious one (it has the same
        choices, minus what that one booked) and a route needs at most
        2 turns per zone, so the search only looks at the turns around
        the previous arrival. Before that, the drone waits at the start.

        Returns:
            The arrival step (its 'previous' chain is the route).

        Raises:
            NoPathError: If the end hub cannot be reached.
        """
        start, end = self.graph.start, self.graph.end
        span = 2 * len(self.graph.zones)
        first = max(0, self.last_arrival - span)
        best = {first: {start.name: Step(start, first, 0, None, None)}}
        for turn in range(first, self.last_arrival + span + 1):
            layer = best.get(turn, {})
            if end.name in layer:
                return layer[end.name]
            for step in layer.values():
                self._expand(step, best)
        raise NoPathError(f"no route from '{start.name}' to '{end.name}'")

    def _expand(self, step: Step, best: dict[int, dict[str, Step]]) -> None:
        """Try every action of a drone: wait, or fly to a neighbour.

        Args:
            step: Where the drone is.
            best: The search table to fill.
        """
        zone, turn = step.zone, step.turn
        if self._has_room(zone, turn + 1):
            self._offer(best, Step(zone, turn + 1, step.penalty, step, None))
        for link in self.graph.neighbors[zone.name]:
            target = link.other_end(zone)
            arrival = turn + target.cost
            if (target.kind is not ZoneType.BLOCKED
                    and self._link_free(link, turn + 1)
                    and self._has_room(target, arrival)):
                extra = 0 if target.kind is ZoneType.PRIORITY else 1
                self._offer(best, Step(target, arrival, step.penalty + extra,
                                       step, link))

    @staticmethod
    def _offer(best: dict[int, dict[str, Step]], step: Step) -> None:
        """Keep a step if it is the best way found to its cell.

        Two steps in the same cell arrive at the same turn, so the one
        that went through more priority zones wins.

        Args:
            best: The search table.
            step: The new way to reach (step.zone, step.turn).
        """
        layer = best.setdefault(step.turn, {})
        old = layer.get(step.zone.name)
        if old is None or step.penalty < old.penalty:
            layer[step.zone.name] = step

    def _has_room(self, zone: Zone, turn: int) -> bool:
        """Tell if one more drone fits in a zone at the end of a turn.

        Args:
            zone: The zone.
            turn: The turn.

        Returns:
            True if the zone is not full (start and end never are).
        """
        if zone is self.graph.start or zone is self.graph.end:
            return True
        return self.zone_load.get((zone.name, turn), 0) < zone.max_drones

    def _link_free(self, link: Connection, turn: int) -> bool:
        """Tell if one more drone can take off on a connection.

        Args:
            link: The connection.
            turn: The turn of the take-off.

        Returns:
            True if the connection is not full during that turn.
        """
        return self.link_load.get((link.name, turn), 0) < link.capacity

    def _book(self, arrival: Step) -> None:
        """Write a drone's route into the reservation tables.

        A drone uses a connection only on the turn it takes off: a
        restricted connection is freed on the turn the drone lands.

        Args:
            arrival: Last step of the route.
        """
        self.last_arrival = max(self.last_arrival, arrival.turn)
        step = arrival
        while step.previous is not None:
            key = (step.zone.name, step.turn)
            self.zone_load[key] = self.zone_load.get(key, 0) + 1
            if step.link is not None:
                key = (step.link.name, step.previous.turn + 1)
                self.link_load[key] = self.link_load.get(key, 0) + 1
            step = step.previous

    @staticmethod
    def _moves(arrival: Step) -> list[Move]:
        """List the moves of a route, in turn order.

        Args:
            arrival: Last step of the route.

        Returns:
            The moves (see plan()).
        """
        moves: list[Move] = []
        step = arrival
        while step.previous is not None:
            before = step.previous
            if step.link is not None:
                moves.append((step.turn, step.zone.name))
                if step.turn - before.turn == 2:
                    moves.append((before.turn + 1,
                                  f"{before.zone.name}-{step.zone.name}"))
            step = before
        moves.reverse()
        return moves
