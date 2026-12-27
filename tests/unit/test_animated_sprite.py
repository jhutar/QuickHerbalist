"""Tests for AnimatedSprite's clock contract: live sprites tick, stop() kills the tick."""

import sys
import types
from unittest.mock import MagicMock, patch

import pytest

# 1. Setup mocks for Kivy BEFORE importing anything that uses it
kivy_module = types.ModuleType("kivy")
kivy_uix_module = types.ModuleType("kivy.uix")
kivy_widget_module = types.ModuleType("kivy.uix.widget")
kivy_core_module = types.ModuleType("kivy.core")
kivy_core_image_module = types.ModuleType("kivy.core.image")
kivy_clock_module = types.ModuleType("kivy.clock")
kivy_graphics_module = types.ModuleType("kivy.graphics")


class FakeCanvas:
    """Context-manager stand-in for a Kivy canvas."""

    def __enter__(self):
        """Enter the canvas context."""
        return self

    def __exit__(self, *args):
        """Exit the canvas context."""
        return False


class RealWidget:
    """Minimal Kivy Widget stand-in: canvas, size, pos, bind."""

    def __init__(self, **kwargs):
        self.canvas = FakeCanvas()
        self.size = (100, 100)
        self.pos = (0, 0)

    def bind(self, *args, **kwargs):
        pass


class FakeClock:
    """Capture-capable clock: records scheduled callbacks and unschedule calls."""

    def __init__(self):
        self.scheduled = {}  # callback -> timeout
        self.unscheduled = []

    def schedule_interval(self, callback, timeout):
        """Record an interval callback and return it as the cancel event."""
        self.scheduled[callback] = timeout
        return callback

    def unschedule(self, event):
        """Record the unscheduled event and drop it from the active set."""
        self.unscheduled.append(event)
        self.scheduled.pop(event, None)

    def tick_all(self, dt):
        """Fire every still-scheduled interval callback once."""
        for callback in list(self.scheduled):
            callback(dt)


kivy_widget_module.Widget = RealWidget
kivy_core_image_module.Image = MagicMock()
kivy_core_image_module.Image.return_value.texture.get_region.return_value = MagicMock()
kivy_graphics_module.Rectangle = MagicMock()
kivy_graphics_module.Color = MagicMock()
kivy_clock_module.Clock = FakeClock()

kivy_uix_module.widget = kivy_widget_module
kivy_module.uix = kivy_uix_module
kivy_module.core = kivy_core_module
kivy_core_module.image = kivy_core_image_module
kivy_module.clock = kivy_clock_module
kivy_module.graphics = kivy_graphics_module

sys.modules["kivy"] = kivy_module
sys.modules["kivy.uix"] = kivy_uix_module
sys.modules["kivy.uix.widget"] = kivy_widget_module
sys.modules["kivy.core"] = kivy_core_module
sys.modules["kivy.core.image"] = kivy_core_image_module
sys.modules["kivy.clock"] = kivy_clock_module
sys.modules["kivy.graphics"] = kivy_graphics_module

from quick_herbalist.core.animated_sprite import AnimatedSprite  # noqa: E402
from quick_herbalist.core.frame import Frame  # noqa: E402

FRAMES = [
    Frame(atlas_id="frame_0", image="sheet.png", x=0, y=0, w=64, h=64, duration_ms=10),
    Frame(atlas_id="frame_1", image="sheet.png", x=64, y=0, w=64, h=64, duration_ms=10),
]


@pytest.fixture
def clock():
    """A fresh FakeClock patched into the sprite module for one test."""
    fake = FakeClock()
    with patch("quick_herbalist.core.animated_sprite.Clock", fake):
        yield fake


def _make_sprite():
    """Build a two-frame AnimatedSprite with a 10 ms frame duration."""
    return AnimatedSprite("test_sprite", list(FRAMES))


def test_live_sprite_advances_controller_on_clock_tick(clock):
    """A live sprite's scheduled callback ticks its controller and reloads frames."""
    sprite = _make_sprite()

    assert clock.scheduled[sprite.update] == 0.01
    assert sprite.current_frame_index == 0

    clock.tick_all(0.02)  # 20 ms > 10 ms frame duration

    assert sprite.current_frame_index == 1


def test_stop_unschedules_stored_event_exactly_once(clock):
    """stop() unschedules the stored clock event; a second stop() is a no-op."""
    sprite = _make_sprite()
    event = sprite._event
    assert event is not None

    sprite.stop()
    sprite.stop()

    assert clock.unscheduled == [event]
    assert event not in clock.scheduled
    assert sprite._event is None


def test_stopped_sprite_no_longer_advances_controller(clock):
    """After stop() the clock no longer fires the callback, so the controller freezes."""
    sprite = _make_sprite()
    sprite.stop()

    clock.tick_all(0.5)

    assert sprite.controller.current_frame_index == 0
    assert sprite.controller.current_time == 0.0
