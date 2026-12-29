"""Tests for game command-line argument parsing."""

from quick_herbalist.cli import parse_args


def test_parse_args_defaults_debug_off():
    """No flags leaves debug mode disabled."""
    assert parse_args([]).debug is False


def test_parse_args_enables_debug_flag():
    """The --debug flag turns debug mode on."""
    assert parse_args(["--debug"]).debug is True
