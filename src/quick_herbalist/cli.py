"""Command-line entry point: argument parsing and app startup."""

import argparse
import os

from quick_herbalist import debug


def parse_args(argv=None):
    """Parse game CLI arguments and return the argparse namespace."""
    parser = argparse.ArgumentParser(
        prog="quick-herbalist",
        description="Quick Herbalist game",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="draw red bounding boxes over sprites",
    )
    return parser.parse_args(argv)


def main(argv=None):
    """Parse options, configure debug mode, then start the Kivy app."""
    args = parse_args(argv)
    debug.enabled = args.debug
    # Kivy parses sys.argv at import time and would eat our flags (--debug is
    # also a Kivy logging flag); disable its parser now that we own the CLI.
    os.environ["KIVY_NO_ARGS"] = "1"
    from quick_herbalist.app import QuickHerbalistApp

    QuickHerbalistApp().run()
