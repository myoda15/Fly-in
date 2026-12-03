#!/usr/bin/env python3
"""Fly-in: move a fleet of drones from the start hub to the end hub."""

import argparse
import os
import sys

from flyin.display import Display
from flyin.errors import FlyInError
from flyin.parser import MapParser
from flyin.planner import Planner


class FlyIn:
    """The program: read the map, plan the routes, print the turns."""

    def __init__(self) -> None:
        """Describe the command line options."""
        self.options = argparse.ArgumentParser(
            description="Route a fleet of drones through a network.")
        self.options.add_argument("map", help="path of the map file")
        self.options.add_argument(
            "--visual", action="store_true",
            help="also show the content of every zone after each turn")

    def run(self) -> int:
        """Run the program.

        Returns:
            The exit status: 0 on success, 1 on error.
        """
        args = self.options.parse_args()
        try:
            graph = MapParser().parse(args.map)
            planner = Planner(graph)
            plans = planner.plan()
            display = Display(graph, plans, planner, sys.stdout.isatty())
            display.show(args)
        except FlyInError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("Interrupted.", file=sys.stderr)
            return 1
        except BrokenPipeError:
            # The program reading the output (like `head`) has stopped:
            # send the rest to /dev/null, so that Python does not fail
            # again when it exits.
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
            return 1
        return 0


if __name__ == "__main__":
    sys.exit(FlyIn().run())
