"""Tests for game command-line parsing and startup wiring."""

import sys
import types

from quick_herbalist import cli, debug


def test_parse_args_defaults_debug_off():
    """No flags leaves debug mode disabled."""
    assert cli.parse_args([]).debug is False


def test_parse_args_enables_debug_flag():
    """The --debug flag turns debug mode on."""
    assert cli.parse_args(["--debug"]).debug is True


def test_main_sets_debug_flag_and_runs_app(monkeypatch):
    """main() parses flags, updates debug state, and starts the app."""
    calls = []

    class FakeApp:
        """Fake Kivy app recording run() calls."""

        def run(self):
            """Record that the app was started."""
            calls.append("run")

    fake_module = types.ModuleType("quick_herbalist.app")
    fake_module.QuickHerbalistApp = FakeApp
    monkeypatch.setitem(sys.modules, "quick_herbalist.app", fake_module)
    monkeypatch.setattr(debug, "enabled", False)
    monkeypatch.setenv("KIVY_NO_ARGS", "0")

    cli.main(["--debug"])

    assert debug.enabled is True
    assert calls == ["run"]
    assert __import__("os").environ["KIVY_NO_ARGS"] == "1"
