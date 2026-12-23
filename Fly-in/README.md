*This project has been created as part of the 42 curriculum by mande-so.*

# Fly-in

## Description

Fly-in moves a fleet of drones from a start zone to an end zone through
a network of connected zones, in as few simulation turns as possible.

The map is a graph: zones are the nodes, connections are the edges.
Every zone holds a limited number of drones (`max_drones`), every
connection lets a limited number of drones take off at the same time
(`max_link_capacity`), and the type of a zone changes how long it takes
to enter it:

| Zone type    | Cost to enter | Notes                                  |
|--------------|---------------|----------------------------------------|
| `normal`     | 1 turn        | default                                |
| `priority`   | 1 turn        | preferred by the pathfinding           |
| `restricted` | 2 turns       | the drone flies on the connection for one turn, then must land |
| `blocked`    | -             | can never be entered                   |

The program reads a map file, plans a route for every drone, then
prints the simulation: one line per turn, with the moves made during
that turn (`D<id>-<zone>`, or `D<id>-<connection>` while a drone flies
towards a restricted zone, with the name written in the map file). With
`--visual`, a board shows every zone after each turn, and a last line
gives the total number of turns.

The whole project uses only the Python standard library: the graph and
the pathfinding are written from scratch.

## Instructions

Requirements: Python 3.10 or later.

The maps are not part of the repository: they come with the subject
(`maps.tar.gz` on the project page). Extract them at the root of the
project, so that the paths look like `maps/easy/01_linear_path.txt`.

```sh
make install            # create .venv and install flake8 + mypy
make run                # run the default map (maps/easy/01_linear_path.txt)
make run MAP=maps/hard/03_ultimate_challenge.txt
make run MAP=maps/hard/02_capacity_hell.txt ARGS=--visual
make debug MAP=...      # run under pdb
make lint               # flake8 + mypy with the flags of the subject
make lint-strict        # flake8 + mypy --strict
make clean              # remove caches
```

Without make:

```sh
python3 main.py <map_file>            # the subject's output format
python3 main.py <map_file> --visual   # same, plus the board after each turn
```

The program never needs anything installed to run; `make install` only
installs the lint tools.

### Errors

Every problem stops the program with a message on stderr and exit
status 1. For example, with three broken maps:

```text
$ python3 main.py unknown_zone_type.txt
Error: line 3: invalid zone type 'teleport' (expected normal, blocked, restricted or priority)
$ python3 main.py duplicate_connection.txt
Error: line 6: connection relay-start is defined twice
$ python3 main.py unreachable_goal.txt
Error: no route from 'start' to 'goal'
```

The parser checks: `nb_drones` first and positive, exactly one
`start_hub` and one `end_hub`, unique zone names without dashes, integer
coordinates, valid metadata blocks (`key=value`, known keys, no repeated
key), valid zone types, positive capacities, connections between zones
defined on earlier lines, no self-connection and no duplicate
connection (`a-b` and `b-a` are the same). A `max_drones` given to the
start or end hub is ignored, not checked: these two zones have no limit.
A valid map that cannot be solved (disconnected graph, blocked only
path, blocked start hub) is not a parse error: the planner reports it,
for example `Error: no route from 'start' to 'goal'`.

## Algorithm explanation

### The idea

Drones are planned **one after the other**. A **reservation table**
remembers what the drones already planned will do, turn by turn. Each
new drone looks for the route that reaches the end the soonest without
breaking any capacity in that table, then writes (books) its route in
the table. This is known as *prioritized planning* or *cooperative
pathfinding with a reservation table*.

### The reservation table

Two dictionaries in `Planner`:

- `zone_load[(zone, turn)]`: how many drones are in that zone at the
  end of that turn;
- `link_load[(connection, turn)]`: how many drones take off on that
  connection during that turn.

A drone may end a turn in a zone only if `zone_load < max_drones`
(the start and end hubs have no limit), and may take off on a
connection only if `link_load < max_link_capacity`.

### Searching the route of one drone

The search works on cells *(zone, turn)*: "the drone is in this zone at
the end of this turn". It is a breadth-first search over time: the
table `best[turn][zone]` is filled turn after turn. From a cell
*(zone, t)* the drone can:

- **wait**: go to *(zone, t+1)* if the zone still has room at *t+1*;
- **fly to a neighbour** that is not blocked: go to *(neighbour, t+1)*,
  or *(neighbour, t+2)* if the neighbour is restricted, if the
  connection has room at turn *t+1* and the neighbour has room when the
  drone lands.

Turns are filled in increasing order, so the first turn whose cells
contain the end hub is the **earliest possible arrival**. Each cell
keeps a link to the cell it came from, so the route is read backwards
from the end.

### Why not Dijkstra or A*

- **Dijkstra** is made for moves with different costs. Here the cost is
  the time, and the search already goes through the turns in order: a
  restricted zone is simply written two turns later instead of one. A
  priority queue would add code and give the same arrival.
- **A\*** would also give the same arrival. It could look at fewer
  cells, but it needs a heuristic, and every provided map already runs
  in a few hundredths of a second.

### How each rule is respected

- **Zone capacity**: checked in `_has_room` at the turn the drone is in
  the zone. A drone that leaves a zone is not counted there any more,
  so a single-file column moves forward one step per turn.
- **Connection capacity**: checked in `_link_free` on the turn of the
  take-off.
- **Restricted zones (2 turns)**: the drone takes off at turn *t+1*
  and is booked in the zone at *t+2*. The landing is checked *before*
  the take-off, so the drone can never be stuck on the connection. The
  connection is only booked on the take-off turn: it is free again on
  the turn the drone lands, exactly like the two-drone example of the
  subject (chapter VII.3).
- **Blocked zones**: never offered as a destination.
- **Priority zones**: every cell also keeps a *penalty*: the number of
  zones entered that are not priority. When two ways reach the same
  cell, they arrive at the same turn, and the one with the smaller
  penalty wins. So, between equally fast routes, the drone takes the
  one with more priority zones (and fewer hops, which leaves more room
  for the next drones).

### Why there are no conflicts or deadlocks

Every route is checked against the reservation table before it is
booked, and a booking is never removed, so two drones can never break a
capacity together. A drone can always wait in the start hub, which has
no limit: in the worst case it waits until every earlier drone has
arrived, then flies alone. So every drone always finds a route when one
exists, and if the end hub cannot be reached at all the first drone
finds nothing and the program stops with a clear error.

### Distribution over several paths, and waiting

Nothing special is needed: when the fastest path is booked, the
earliest arrival of the next drone is either a few turns of waiting
(at the start or in front of a bottleneck) or another path, whichever
arrives first. Drones spread over parallel paths by themselves, and
wait only when waiting is faster.

### Keeping the search short

A drone can never arrive before the previous one (it has the same
choices, minus what the previous one booked), and a route needs at most
2 turns per zone. So the search of a drone only looks at the turns from
`last_arrival - 2 * zones` to `last_arrival + 2 * zones`; before that,
the drone simply waits at the start.

### Complexity

With Z zones, C connections and N drones:

- one search: at most 4Z turns, each with at most Z cells and their
  connections: **O(Z x (Z + C))**;
- the whole planning: **O(N x Z x (Z + C))**, linear in the number of
  drones;
- memory: the reservation tables hold the cells used by the routes,
  **O(N x Z)**. Each route is computed once and never recalculated.

Every provided map runs in a few hundredths of a second. With 1000
drones on the ultimate challenge the run takes about 2 seconds, with
10000 drones about 20 seconds.

### Results on the provided maps

| Map                                    | Drones | Optimum | Fly-in |
|----------------------------------------|-------:|--------:|-------:|
| easy/01_linear_path                    |      2 |       4 |      4 |
| easy/02_simple_fork                    |      4 |       4 |      4 |
| easy/03_basic_capacity                 |      4 |       4 |      4 |
| medium/01_dead_end_trap                |      5 |       8 |      8 |
| medium/02_circular_loop                |      6 |      10 |     10 |
| medium/03_priority_puzzle              |      5 |       6 |      6 |
| hard/01_maze_nightmare                 |      8 |      13 |     13 |
| hard/02_capacity_hell                  |     12 |      16 |     16 |
| hard/03_ultimate_challenge             |     15 |      26 |     26 |
| challenger/01_the_impossible_dream     |     25 |      43 |     43 |

### Trade-offs

The planning is greedy: a drone never changes the route of a drone
planned before it. It reaches the optimum on every provided map, but it
is not guaranteed to be optimal on every possible map: on randomly
generated maps used during development, about 1 map in 100 needed more
turns than the optimum, once 40% more: the first drones all took a small
priority zone, and the drones planned after them had to wait for it
while an equally fast path stayed empty. The search window also leaves
out routes that would stay in the air longer than 2 turns per zone; in
the same tests this never changed a result. A method that is always
optimal (for
example min-cost flows over a time-expanded graph) is much longer and
harder to read; this one stays short and easy to check.

## Visual representation

- **Colors**: when the output goes to a terminal, each move is printed
  in the color of the zone the drone flies to (the `color=` of the
  map). A drone flying towards a restricted zone is printed in the color
  of that zone. The subject allows any word as a color, so a color the
  program does not know is not an error: that zone is printed without
  color. When the output goes to a file or a pipe, there are no colors.
  Either way every line is one turn, in the exact format of the subject,
  so `python3 main.py <map> | wc -l` counts the turns.
- **`--visual`**: after each turn, a board lists every zone, in its
  color, with how full it is (`used/capacity`) and the drones inside
  it, the number of drones still waiting at the start and already
  delivered at the end, and the drones flying on a restricted
  connection, with how full that connection is (read from the
  reservation table of the planner). A summary line ends the run.

It shows the whole state of the network at every turn: you can follow
one drone, see where queues form in front of bottlenecks, check that no
zone ever holds more drones than allowed, and see restricted flights
take two turns. Here with the two drones of the subject that queue for a
restricted connection (chapter VII.3):

```text
$ cat restricted_queue.txt
nb_drones: 2
start_hub: start 0 0 [color=green]
hub: bunker 1 0 [zone=restricted color=red]
end_hub: goal 2 0 [color=yellow]
connection: start-bunker [max_link_capacity=1]
connection: bunker-goal
$ python3 main.py restricted_queue.txt --visual
Turn 1: D1-start-bunker
    start   1 waiting
    bunker  0/1  .
    goal    0 delivered
    start-bunker  1/1  D1 (in flight)
Turn 2: D1-bunker D2-start-bunker
    start   0 waiting
    bunker  1/1  D1
    goal    0 delivered
    start-bunker  1/1  D2 (in flight)
Turn 3: D1-goal D2-bunker
    start   0 waiting
    bunker  1/1  D2
    goal    1 delivered
Turn 4: D2-goal
    start   0 waiting
    bunker  0/1  .
    goal    2 delivered
2 drones delivered in 4 turns.
```

## Example input and output

The example map of the subject (chapter VI), saved as `subject_example.txt`:

```text
nb_drones: 5

start_hub: hub 0 0 [color=green]
end_hub: goal 10 10 [color=yellow]
hub: roof1 3 4 [zone=restricted color=red]
hub: roof2 6 2 [zone=normal color=blue]
hub: corridorA 4 3 [zone=priority color=green max_drones=2]
hub: tunnelB 7 4 [zone=normal color=red]
hub: obstacleX 5 5 [zone=blocked color=gray]
connection: hub-roof1
connection: hub-corridorA
connection: roof1-roof2
connection: roof2-goal
connection: corridorA-tunnelB [max_link_capacity=2]
connection: tunnelB-goal
```

```text
$ python3 main.py subject_example.txt
D1-corridorA D3-hub-roof1
D1-tunnelB D2-corridorA D3-roof1 D5-hub-roof1
D1-goal D2-tunnelB D3-roof2 D4-corridorA D5-roof1
D2-goal D3-goal D4-tunnelB D5-roof2
D4-goal D5-goal
```

D1, D2 and D4 take the priority corridor; D3 and D5 take the
restricted roof, which costs one more turn but runs in parallel. All 5
drones arrive in 5 turns.

## Project structure

```text
main.py            FlyIn: command line options, error messages, exit status
flyin/graph.py     ZoneType, Zone, Connection and Graph (adjacency list)
flyin/parser.py    MapParser: reads and checks the map file
flyin/planner.py   Planner: reservation table and search of each route
flyin/display.py   Display: one line per turn, colors, --visual board
flyin/errors.py    FlyInError, ParseError, NoPathError
```

## Resources

- D. Silver, *Cooperative Pathfinding*, AIIDE 2005: the reservation
  table idea used by the planner.
- Multi-agent pathfinding: https://en.wikipedia.org/wiki/Multi-agent_pathfinding
- Breadth-first search: https://en.wikipedia.org/wiki/Breadth-first_search
- ANSI escape codes (terminal colors): https://en.wikipedia.org/wiki/ANSI_escape_code
- Python documentation (`argparse`, `enum`): https://docs.python.org/3/
- PEP 257 (docstrings): https://peps.python.org/pep-0257/
- flake8: https://flake8.pycqa.org/ and mypy: https://mypy.readthedocs.io/

### Use of AI

An AI assistant (Claude) was used to compare the subject with the
evaluation sheet, to propose a simpler routing method than a first
version of the project, to write the code of this version, to write
extra test maps and a separate checker (not part of the repository)
that replays every output against the rules, and to draft this README.
All of it was reviewed and tested before being kept.
