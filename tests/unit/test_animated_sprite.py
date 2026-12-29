"""Tests for AnimatedSprite's lifetime contract: attached Sprites tick, detached ones stop."""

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
    """Minimal Kivy Widget stand-in with parent change events and root-window lookup."""

    def __init__(self, **kwargs):
        self.canvas = FakeCanvas()
        self.size = (100, 100)
        self.pos = (0, 0)
        self.children = []
        self._parent = None
        self._parent_callbacks = []

    @property
    def parent(self):
        """Return the current parent widget or window."""
        return self._parent

    @parent.setter
    def parent(self, value):
        """Update parent and dispatch Kivy-style on_parent and bound parent callbacks."""
        self._parent = value
        handler = getattr(self, "on_parent", None)
        if handler is not None:
            handler(self, value)
        for callback in list(self._parent_callbacks):
            callback(self, value)

    def bind(self, **kwargs):
        """Record parent callbacks; other widget property bindings are ignored."""
        callback = kwargs.get("parent")
        if callback is not None:
            self._parent_callbacks.append(callback)

    def unbind(self, **kwargs):
        """Drop parent callbacks previously registered with bind()."""
        callback = kwargs.get("parent")
        if callback in self._parent_callbacks:
            self._parent_callbacks.remove(callback)

    def add_widget(self, widget):
        """Add a child and set its parent like Kivy Widget.add_widget."""
        self.children.append(widget)
        widget.parent = self

    def remove_widget(self, widget):
        """Detach a child and clear its parent like Kivy Widget.remove_widget."""
        if widget in self.children:
            self.children.remove(widget)
            widget.parent = None

    def clear_widgets(self):
        """Detach every child, firing parent changes for each subtree."""
        for child in list(self.children):
            self.remove_widget(child)

    def get_root_window(self):
        """Return the root window when the ancestor chain reaches one."""
        if self._parent is not None:
            return self._parent.get_root_window()
        return None


class FakeWindow:
    """Stand-in for Kivy Window: the root that makes attached Sprites live."""

    def __init__(self):
        self.children = []

    def get_root_window(self):
        """Return self: a window is the root of the widget tree."""
        return self

    def add_widget(self, widget):
        """Attach a top-level widget to the window."""
        self.children.append(widget)
        widget.parent = self

    def remove_widget(self, widget):
        """Detach a top-level widget from the window."""
        if widget in self.children:
            self.children.remove(widget)
            widget.parent = None


class FakeClock:
    """Capture-capable clock: records scheduled callbacks and unschedule calls."""

    def __init__(self):
        self.scheduled = {}  # callback -> timeout
        self.schedule_calls = []
        self.unscheduled = []

    def schedule_interval(self, callback, timeout):
        """Record an interval callback and return it as the cancel event."""
        self.schedule_calls.append(callback)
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
kivy_graphics_module.Line = MagicMock()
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

from quick_herbalist import debug  # noqa: E402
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


def test_new_sprite_schedules_no_clock_until_attached_to_window(clock):
    """Construction alone does not start a Clock tick; attaching starts it."""
    sprite = _make_sprite()
    assert clock.scheduled == {}

    window = FakeWindow()
    window.add_widget(sprite)

    assert clock.scheduled[sprite.update] == 0.01


def test_attached_sprite_advances_controller_on_clock_tick(clock):
    """An attached sprite's Clock callback ticks its controller and reloads frames."""
    window = FakeWindow()
    sprite = _make_sprite()
    window.add_widget(sprite)

    assert sprite.current_frame_index == 0
    clock.tick_all(0.02)  # 20 ms > 10 ms frame duration
    assert sprite.current_frame_index == 1


def test_nested_sprite_schedules_when_ancestor_reaches_window(clock):
    """A Sprite inside a wrapper starts only once the wrapper chain reaches a window."""
    window = FakeWindow()
    wrapper = RealWidget()
    sprite = _make_sprite()

    wrapper.add_widget(sprite)
    assert clock.scheduled == {}

    window.add_widget(wrapper)
    assert clock.scheduled[sprite.update] == 0.01


def test_detaching_sprite_unschedules_clock_and_freezes_animation(clock):
    """Detaching a Sprite unschedules its Clock event; further ticks do not move it."""
    window = FakeWindow()
    sprite = _make_sprite()
    window.add_widget(sprite)
    event = sprite._event

    window.remove_widget(sprite)
    clock.tick_all(0.5)

    assert clock.unscheduled == [event]
    assert event not in clock.scheduled
    assert sprite._event is None
    assert sprite.current_frame_index == 0
    assert sprite.current_time == 0.0


def test_detaching_nested_ancestor_stops_attached_sprite(clock):
    """Detaching a wrapper stops its child Sprite even though its direct parent stays."""
    window = FakeWindow()
    wrapper = RealWidget()
    sprite = _make_sprite()
    window.add_widget(wrapper)
    wrapper.add_widget(sprite)

    window.remove_widget(wrapper)

    assert sprite._event is None
    assert clock.scheduled == {}


def test_clearing_wrapper_container_stops_nested_sprite(clock):
    """Clearing a render container stops Sprites nested inside dropped chip rows."""
    window = FakeWindow()
    container = RealWidget()
    row = RealWidget()
    sprite = _make_sprite()
    window.add_widget(container)
    container.add_widget(row)
    row.add_widget(sprite)

    container.clear_widgets()

    assert sprite._event is None
    assert clock.scheduled == {}


def test_reattaching_ancestor_reschedules_clock_without_duplicates(clock):
    """Moving a detached subtree back into the window resumes its Sprite once."""
    window = FakeWindow()
    wrapper = RealWidget()
    sprite = _make_sprite()
    window.add_widget(wrapper)
    wrapper.add_widget(sprite)

    window.remove_widget(wrapper)
    window.add_widget(wrapper)

    assert clock.scheduled[sprite.update] == 0.01
    assert clock.schedule_calls.count(sprite.update) == 2
    clock.tick_all(0.02)
    assert sprite.current_frame_index == 1


def test_debug_mode_draws_orange_sprite_box_and_red_hitbox(clock, monkeypatch):
    """Debug mode draws an orange sprite box and a scaled red hitbox inside it."""
    monkeypatch.setattr(debug, "enabled", True)
    sprite_line = MagicMock()
    hitbox_line = MagicMock()
    with (
        patch(
            "quick_herbalist.core.animated_sprite.Line",
            side_effect=[sprite_line, hitbox_line],
        ) as line_cls,
        patch("quick_herbalist.core.animated_sprite.Color") as color_cls,
    ):
        sprite = AnimatedSprite("test_sprite", list(FRAMES), hitbox=(0, 0, 32, 32))

    assert sprite._debug_rect is sprite_line
    assert sprite._debug_hitbox_rect is hitbox_line
    color_cls.assert_any_call(1, 0.5, 0, 1)
    color_cls.assert_any_call(1, 0, 0, 1)
    calls = line_cls.call_args_list
    assert calls[0].kwargs == {"rectangle": (0, 0, 100, 100), "width": 1.5}
    assert calls[1].kwargs == {"rectangle": (0, 0, 50, 50), "width": 1.5}
    sprite.pos = (10, 20)
    sprite.size = (200, 100)
    sprite.update_rect()
    assert sprite._debug_rect.rectangle == (10, 20, 200, 100)
    assert sprite._debug_hitbox_rect.rectangle == (10, 20, 100, 50)


def test_debug_mode_off_adds_no_bounding_box(clock, monkeypatch):
    """Without debug mode no debug rectangles are created."""
    monkeypatch.setattr(debug, "enabled", False)
    sprite = AnimatedSprite("test_sprite", list(FRAMES), hitbox=(0, 0, 32, 32))
    assert sprite._debug_rect is None
    assert sprite._debug_hitbox_rect is None
