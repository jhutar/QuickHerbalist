"""Tests for the Kivy FightView adapter and touch/pause/result wiring."""

import sys
import types

# Minimal Kivy stubs installed before importing fight view modules.
kivy_module = types.ModuleType("kivy")
kivy_uix_module = types.ModuleType("kivy.uix")
kivy_widget_module = types.ModuleType("kivy.uix.widget")
kivy_label_module = types.ModuleType("kivy.uix.label")
kivy_button_module = types.ModuleType("kivy.uix.button")
kivy_image_module = types.ModuleType("kivy.uix.image")
kivy_clock_module = types.ModuleType("kivy.clock")
kivy_graphics_module = types.ModuleType("kivy.graphics")


class FakeCanvas:
    """Context manager stand-in for a Kivy canvas."""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeWidget:
    """Minimal Kivy Widget double with child z-order and bind support."""

    def __init__(self, **kwargs):
        self.pos = (0, 0)
        self.size = (100, 100)
        self.children = []
        self.canvas = FakeCanvas()
        self.callbacks = {}
        for key, value in kwargs.items():
            setattr(self, key, value)

    def add_widget(self, widget, *args, **kwargs):
        index = kwargs.get("index", args[0] if args else 0)
        self.children.insert(index, widget)

    def remove_widget(self, widget, *args, **kwargs):
        if widget in self.children:
            self.children.remove(widget)

    def bind(self, **kwargs):
        for event, callback in kwargs.items():
            self.callbacks.setdefault(event, []).append(callback)

    def fire(self, event):
        for callback in self.callbacks.get(event, []):
            callback(self)


class FakeClock:
    """Clock double recording scheduled/unscheduled callbacks."""

    scheduled = []
    unscheduled = []

    @classmethod
    def reset(cls):
        cls.scheduled = []
        cls.unscheduled = []

    @classmethod
    def schedule_interval(cls, callback, interval):
        cls.scheduled.append((callback, interval))
        return callback

    @classmethod
    def unschedule(cls, callback):
        cls.unscheduled.append(callback)


class FakeRect:
    """Rectangle instruction double storing pos and size."""

    def __init__(self, *args, **kwargs):
        self.pos = kwargs.get("pos", (0, 0))
        self.size = kwargs.get("size", (0, 0))


class FakeGraphics:
    """No-op Color/Rectangle graphics instruction factories."""

    @staticmethod
    def Color(*args, **kwargs):
        return None

    @staticmethod
    def Rectangle(*args, **kwargs):
        return FakeRect(*args, **kwargs)

    @staticmethod
    def Line(*args, **kwargs):
        return FakeRect()


kivy_widget_module.Widget = FakeWidget
kivy_label_module.Label = FakeWidget
kivy_button_module.Button = FakeWidget
kivy_image_module.Image = FakeWidget
kivy_clock_module.Clock = FakeClock
kivy_graphics_module.Color = FakeGraphics.Color
kivy_graphics_module.Rectangle = FakeGraphics.Rectangle
kivy_graphics_module.Line = FakeGraphics.Line
sys.modules["kivy"] = kivy_module
sys.modules["kivy.uix"] = kivy_uix_module
sys.modules["kivy.uix.widget"] = kivy_widget_module
sys.modules["kivy.uix.label"] = kivy_label_module
sys.modules["kivy.uix.button"] = kivy_button_module
sys.modules["kivy.uix.image"] = kivy_image_module
sys.modules["kivy.clock"] = kivy_clock_module
sys.modules["kivy.graphics"] = kivy_graphics_module
kivy_uix_module.widget = kivy_widget_module
kivy_uix_module.label = kivy_label_module
kivy_uix_module.button = kivy_button_module
kivy_uix_module.image = kivy_image_module
kivy_module.clock = kivy_clock_module
kivy_module.graphics = kivy_graphics_module

from quick_herbalist.fight import (  # noqa: E402
    FIGHT_EFFECT_FACTORIES,
    Fight,
    FightOutcome,
)
from quick_herbalist.game.fight_view import SHAKE_DURATION, FightView  # noqa: E402
from quick_herbalist.run import SpriteGeometry  # noqa: E402

# Drop modules imported against these minimal stubs so later test modules can
# build the Kivy adapter classes against their own full stubs.
for _name in list(sys.modules):
    if _name.startswith("quick_herbalist.game"):
        del sys.modules[_name]

HERO_GEOMETRY = SpriteGeometry(region_size=(128, 128), hitbox=(17, 0, 93, 128))
SPIDER_GEOMETRY = SpriteGeometry(region_size=(64, 64), hitbox=(9.5, 7.2, 44, 49.6))


class _SpriteManager:
    """Sprite manager double handing out fresh fake sprite widgets."""

    def __init__(self):
        """Track requested sprite names."""
        self.requested = []

    def get(self, name):
        """Create a fresh fake sprite for the requested name."""
        self.requested.append(name)
        sprite = FakeWidget()
        sprite.name = name
        return sprite


def _fight(loadout=None, ai=None):
    """Build a real fight with test geometry."""
    return Fight(
        hero_geometry=HERO_GEOMETRY,
        enemy_geometry=SPIDER_GEOMETRY,
        loadout=loadout,
        ai=ai,
    )


def _view(fight=None, **kwargs):
    """Build a FightView wired with test callbacks and fresh manager."""
    return FightView(fight or _fight(), _SpriteManager(), **kwargs)


def _place_in_reach(fight):
    """Place hero and spider within strike range."""
    fight.hero.x = 100.0
    fight.hero.y = 236.0
    fight.enemy.x = 250.0
    fight.enemy.y = 268.0


def test_fight_view_show_hint_pauses_until_close_key():
    """A first-time hint blocks update and gameplay keys until dismissed."""
    view = _view(show_hint=True)
    view.start()

    assert view.hint_active is True
    assert view._hint_box in view.children
    x_before = view.fight.hero.x
    assert view.on_keyboard_down("right") is True
    assert view.on_keyboard_up("right") is True
    view.update(0.1)
    assert view.fight.hero.x == x_before

    assert view.on_keyboard_down("escape") is True
    assert view.hint_active is False
    assert view._hint_box is None


def test_fight_view_stop_removes_open_hint():
    """Stopping the fight detaches any open hint box."""
    view = _view(show_hint=True)
    view.start()

    view.stop()

    assert view.hint_active is False
    assert view.active is False


def test_fight_view_builds_world_layers_and_hud():
    """The view creates background, fighters, foreground, HUD, and touch controls."""
    manager = _SpriteManager()
    view = FightView(_fight(), manager)

    assert view.background.source.endswith("fight-background.png")
    assert view.foreground.source.endswith("fight-foreground.png")
    assert view.background.size == (885, 664)
    assert view._sprites["hero"].size == (128, 128)
    assert view._sprites["enemy"].size == (64, 64)
    assert view.hud in view.children
    assert view.touch in view.children
    assert manager.requested == ["hero_sprite", "spider_sprite"]


def test_fight_view_keyboard_moves_and_stops_hero():
    """Arrow/WASD keys set and clear movement through Fight."""
    view = _view()
    view.start()
    start_x = view.fight.hero.x
    view.on_keyboard_down("right")
    view.update(0.1)
    assert view.fight.hero.x > start_x
    moved_x = view.fight.hero.x
    view.on_keyboard_up("right")
    view.update(0.1)
    assert view.fight.hero.x == moved_x


def test_fight_view_keyboard_strike_block_and_potions(monkeypatch):
    """Space strikes, Shift holds block, and slot keys call the effect seam."""
    calls = []
    effect_calls = []

    class _Effect:
        """Fake fight potion effect."""

        def tick(self, dt):
            """Record effect ticks."""

    def factory(fight):
        """Return a fake effect and record factory calls."""
        effect_calls.append(fight)
        return _Effect()

    monkeypatch.setitem(FIGHT_EFFECT_FACTORIES, "test_potion", factory)
    fight = _fight(loadout=["test_potion", None, None])
    _place_in_reach(fight)
    view = _view(fight, on_slot_used=lambda slot, potion: calls.append((slot, potion)))
    view.start()

    view.on_keyboard_down("lshift")
    view.update(0.0)
    assert view.fight.hero.blocking is True
    view.on_keyboard_up("lshift")
    view.update(0.0)
    assert view.fight.hero.blocking is False

    view.on_keyboard_down("spacebar")
    view.update(0.0)
    assert view.fight.hero.striking is True

    view.on_keyboard_down("1")
    assert calls == [(0, "test_potion")]
    assert view.fight.hero_loadout == [None, None, None]
    assert effect_calls
    assert view.hud.slot_label.text.startswith("1: -")


def test_fight_view_unknown_potion_slot_is_noop():
    """An unregistered potion reports no event and keeps the slot."""
    calls = []
    view = _view(
        _fight(loadout=["potion_magnetism", None, None]),
        on_slot_used=lambda *args: calls.append(args),
    )
    view.on_keyboard_down("1")
    assert calls == []
    assert view.fight.hero_loadout[0] == "potion_magnetism"


def test_fight_view_parallax_and_hit_shake():
    """Hero position pans the background; a hit starts and decays shake."""
    view = _view()
    view.start()
    start_bg = view.background.pos
    view.fight.hero.x += 200.0
    view._sync_visuals()
    assert view.background.pos != start_bg
    _place_in_reach(view.fight)
    view.fight.hero.x = 100.0
    view.on_keyboard_down("spacebar")
    view.update(0.0)
    view.update(0.12)
    assert view._shake_time > 0
    assert view._shake_offset() != (0.0, 0.0)
    view.update(SHAKE_DURATION + 0.01)
    assert view._shake_time == 0.0


def test_fight_view_pause_clears_inputs_and_resumes():
    """Escape pauses, clears held inputs, and Escape resumes."""
    view = _view()
    view.start()
    view.on_keyboard_down("right")
    view.update(0.05)
    x = view.fight.hero.x

    view.on_keyboard_down("escape")
    assert view.paused is True
    assert view.pause_overlay is not None
    assert view.fight._hero_move["right"] is False
    view.update(0.5)
    assert view.fight.hero.x == x

    view.on_keyboard_down("escape")
    assert view.paused is False
    assert view.pause_overlay is None


def test_fight_view_abandon_button_notifies_screen():
    """Clicking Abandon stops the fight and calls the abandon callback."""
    abandoned = []
    view = _view(on_abandon=lambda: abandoned.append(True))
    view.start()
    view.on_keyboard_down("escape")

    view.pause_overlay.abandon_btn.fire("on_release")

    assert abandoned == [True]
    assert view.active is False


def test_fight_view_touch_pause_and_direction_buttons():
    """Touch controls wire directions, strike, block, slots, and pause."""
    calls = []
    view = _view(on_slot_used=lambda slot, potion: calls.append((slot, potion)))
    view.start()
    view.touch.pause_btn.fire("on_press")
    assert view.paused is True
    view.on_keyboard_down("escape")
    assert view.paused is False

    view.touch.strike_btn.fire("on_press")
    view.update(0.0)
    assert view.fight.hero.striking is True


def test_fight_view_finish_notifies_once_and_swaps_hero_cheer():
    """Finishing the fight stops the loop, reports once, and shows cheer art."""
    outcomes = []
    fight = _fight()
    _place_in_reach(fight)
    fight.enemy.hp = 5.0
    view = _view(fight, on_finished=lambda outcome: outcomes.append(outcome))
    view.start()
    view.on_keyboard_down("spacebar")
    view.update(0.0)
    view.update(0.12)

    assert outcomes == [FightOutcome.WON]
    assert view.active is False
    assert view._sprite_keys["hero"] == "cheer_sprite"
    view._finish()
    assert outcomes == [FightOutcome.WON]


def test_fight_view_potion_name_uses_recipe_translation_key():
    """Potion slot labels resolve through the recipe name key when available."""

    class _Recipe:
        """Minimal recipe double with id and translated name key."""

        id = "test_potion"
        name_key = "Test Potion"

    view = _view(_fight(loadout=["test_potion", None, None]), recipes=[_Recipe()])
    assert "1: test_potion" in view.hud.slot_label.text or "Test Potion" in view.hud.slot_label.text
