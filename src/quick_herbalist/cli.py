"""Command-line argument parsing for the game entry point."""

import argparse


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
