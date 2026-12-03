"""Errors that stop the program with a clear message."""


class FlyInError(Exception):
    """Base class of every error shown to the user."""


class ParseError(FlyInError):
    """The map file cannot be read or breaks a rule of the format."""


class NoPathError(FlyInError):
    """The map is valid, but no route joins the start and the end hub."""
