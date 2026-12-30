"""Adapter tests for GameView and visual widgets against the Kivy-free Run."""

import sys
import types
from unittest.mock import MagicMock

import pytest

# Setup mocks for Kivy BEFORE importing anything that uses it
kivy_module = types.ModuleType("kivy")
kivy_uix_module = types.ModuleType("kivy.uix")
kivy_widget_module = types.ModuleType("kivy.uix.widget")
kivy_label_module = types.ModuleType("kivy.uix.label")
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
    """Minimal Kivy Widget double with child z-order and touch dispatch."""

    def __init__(self, **kwargs):
        """Create a fake widget with a canvas, size, pos, and child list."""
        self.size = (100, 100)
        self.pos = (0, 0)
        self.canvas = FakeCanvas()
        self.children = []

    def add_widget(self, child, *args, **kwargs):
        """Insert a child at the front by default, or at an explicit index."""
        index = kwargs.get("index", args[0] if args else 0)
        self.children.insert(index, child)

    def remove_widget(self, child, *args, **kwargs):
        """Remove a child if present."""
        if child in self.children:
            self.children.remove(child)

    def on_touch_down(self, touch):
        """Default propagation: front-most child gets the touch first."""
        for child in self.children[:]:
            if hasattr(child, "on_touch_down") and child.on_touch_down(touch):
                return True
        return False

    def bind(self, *args, **kwargs):
        """Accept binding calls without tracking."""
        pass


kivy_widget_module.Widget = RealWidget
kivy_uix_module.widget = kivy_widget_module
kivy_uix_module.label = kivy_label_module
kivy_module.uix = kivy_uix_module
kivy_module.clock = kivy_clock_module
kivy_module.graphics = kivy_graphics_module

sys.modules["kivy"] = kivy_module
sys.modules["kivy.uix"] = kivy_uix_module
sys.modules["kivy.uix.widget"] = kivy_widget_module
sys.modules["kivy.uix.label"] = kivy_label_module
sys.modules["kivy.clock"] = kivy_clock_module
sys.modules["kivy.graphics"] = kivy_graphics_module

kivy_clock_module.Clock = MagicMock()
kivy_graphics_module.Color = MagicMock()
kivy_graphics_module.Rectangle = MagicMock()
kivy_graphics_module.Line = MagicMock()
kivy_label_module.Label = MagicMock(side_effect=lambda **kwargs: MagicMock(**kwargs))

# Import the code under test
from quick_herbalist.core.level_config import LevelDefinition  # noqa: E402
from quick_herbalist.game import (  # noqa: E402
    SCREEN_W,
    Background,
    CrackingLand,
    GameView,
    Player,
)
from quick_herbalist.game.hints import (  # noqa: E402
    _BG,
    HintBox,
    fight_hint_text,
    hint_text,
    potions_hint_text,
)
from quick_herbalist.game.hud import GameHud  # noqa: E402
from quick_herbalist.potions import Recipe  # noqa: E402
from quick_herbalist.run import (  # noqa: E402
    ENTITY_TYPES,
    HINT_TRIGGER_DEPTH,
    ActiveEffect,
    Flower,
    Hill,
    HintDue,
    Outcome,
    Run,
    SpriteGeometry,
    Stone,
)


def _make_sprite_manager():
    """Build a sprite manager mock whose get() returns one shared sprite."""
    sprite_manager = MagicMock()
    sprite = MagicMock()
    sprite.frames_data = [{"w": 64, "h": 64}]
    sprite_manager.get.return_value = sprite
    return sprite_manager


def _make_unique_sprite_manager():
    """Build a sprite manager mock whose get() returns a fresh sprite per call."""
    sprite_manager = MagicMock()

    def make_sprite(name):
        """Create one fresh sprite mock for the requested sprite name."""
        sprite = MagicMock()
        sprite.name = name
        sprite.frames_data = [{"w": 64, "h": 64}]
        return sprite

    sprite_manager.get.side_effect = make_sprite
    return sprite_manager


def _level(background="lvl_bg", entities=None, **overrides):
    """Build a LevelDefinition for scene adapter tests."""
    values = {
        "name": "level1",
        "background": background,
        "distance": 1000.0,
        "start_speed": 3.0,
        "max_speed": 15.0,
        "entities": tuple(entities or ()),
    }
    values.update(overrides)
    return LevelDefinition(**values)


def _geometry(*names, hero=None):
    """Build a geometry mapping for the named sprites plus hero_sprite."""
    mapping = {name: SpriteGeometry(region_size=(64, 64), hitbox=(0, 0, 64, 64)) for name in names}
    mapping["hero_sprite"] = hero or SpriteGeometry(region_size=(128, 128), hitbox=(0, 0, 128, 128))
    return mapping


def _make_run(level=None, **kwargs):
    """Build a Run with hints disabled and geometry for common scene sprites."""
    level = level or _level(entities=())
    kwargs.setdefault("hints_enabled", False)
    geometry = kwargs.pop("geometry", None) or _geometry("lvl_flower", "lvl_stone", "lvl_hill")
    return Run(level, geometry=geometry, **kwargs)


def _make_game_view(run=None, sprite_manager=None, **kwargs):
    """Build a GameView with mocked sprites and a character context."""
    run = run or _make_run()
    sprite_manager = sprite_manager or _make_sprite_manager()
    kwargs.setdefault("character_name", "herb")
    kwargs.setdefault("level_number", 1)
    return GameView(run, sprite_manager, **kwargs)


def _add_entity(run, cls, sprite_name, x, y, entity_id=None):
    """Append a run entity directly with a unique stable id for adapter tests."""
    if entity_id is None:
        entity_id = max((entity.id for entity in run.entities), default=0) + 1
    geometry = SpriteGeometry(region_size=(64, 64), hitbox=(0, 0, 64, 64))
    entity = cls(entity_id, sprite_name, x, y, geometry)
    run.entities.append(entity)
    return entity


def _make_magnet_recipe():
    """Build a real magnetism recipe for scene HUD and keyboard tests."""
    return Recipe(
        id="potion_magnetism",
        name_key="potion_magnetism_name",
        description_key="potion_magnetism_description",
        ingredients={"dandelion_sprite": 1},
        duration_seconds=30.0,
    )


def _make_cheer_manager():
    """Sprite manager handing out distinct hero and cheer sprites."""
    sprite_manager = _make_sprite_manager()
    hero = MagicMock()
    hero.frames_data = [{"w": 64, "h": 64}]
    cheer = MagicMock()
    cheer.frames_data = [{"w": 64, "h": 64}]
    sprite_manager.get.side_effect = lambda name: cheer if name == "cheer_sprite" else hero
    return sprite_manager, hero, cheer


def _make_collect_manager():
    """Sprite manager handing out distinct hero and collecting sprites."""
    sprite_manager = _make_sprite_manager()
    hero = MagicMock()
    hero.frames_data = [{"w": 128, "h": 128}]
    collect = MagicMock()
    collect.frames_data = [{"w": 128, "h": 128}]
    sprite_manager.get.side_effect = lambda name: collect if name == "collecting_sprite" else hero
    sprite_manager.duration.return_value = 0.6
    return sprite_manager, hero, collect


# --- View setup, widget sync, and level content ---


def test_game_view_renders_background_hero_hud():
    """The view adds background, hero, and HUD widgets for the run's level."""
    manager = _make_sprite_manager()
    run = _make_run(_level(background="scene_bg"))
    view = _make_game_view(run, manager)
    assert manager.get.call_args_list[0].args == ("scene_bg",)
    assert view.background in view.children
    assert view.hero in view.children
    assert view.hud in view.children
    assert view.hero.sprite is manager.get.return_value


def test_game_view_uses_level_sprite_names():
    """The view requests the level background and only the sprites it renders."""
    manager = _make_sprite_manager()
    run = _make_run(_level(background="c_bg"))
    view = _make_game_view(run, manager)
    requested = [call.args[0] for call in manager.get.call_args_list]
    assert "c_bg" in requested
    assert "hero_sprite" in requested
    assert "grass_sprite" not in requested

    _add_entity(run, Flower, "lvl_flower", 100, 10)
    _add_entity(run, Stone, "lvl_stone", 200, 10)
    view.update(0.0)
    requested = [call.args[0] for call in manager.get.call_args_list]
    assert "lvl_flower" in requested
    assert "lvl_stone" in requested
    assert "dandelion_sprite" not in requested
    assert "stone_sprite" not in requested


def test_game_view_syncs_entity_widgets_by_stable_id():
    """Entities appear as direct Sprite widgets and follow run positions and sizes."""
    manager = _make_unique_sprite_manager()
    run = _make_run()
    flower = _add_entity(run, Flower, "lvl_flower", 400, 10)
    view = _make_game_view(run, manager)

    view.update(0.0)
    widget = view._entity_widgets[flower.id]
    assert widget in view.children
    assert widget.pos == flower.pos
    assert widget.size == flower.size

    view.update(1.0 / 60)
    assert view._entity_widgets[flower.id].pos == flower.pos


def test_cracking_land_renders_above_background_below_everything_else():
    """Cracking land sits directly above background and behind hero, HUD, entities."""
    manager = _make_unique_sprite_manager()
    run = _make_run()
    flower = _add_entity(run, Flower, "lvl_flower", 120, 100, entity_id=1)
    view = _make_game_view(run, manager)

    view.update(0.0)

    flower_widget = view._entity_widgets[flower.id]
    assert view.cracking in view.children
    assert view.children.index(view.cracking) < view.children.index(view.background)
    assert view.children.index(view.hero) < view.children.index(view.cracking)
    assert view.children.index(view.hud) < view.children.index(view.cracking)
    assert view.children.index(flower_widget) < view.children.index(view.cracking)


def test_hill_spawns_behind_hero_other_entities_in_front():
    """Hills render behind the hero; other entities render in front.

    Regression: add_widget defaults to index 0 (front-most in Kivy), so
    hills used to cover the hero. Hill widget must sit exactly behind hero.
    """
    run = _make_run()
    hill = _add_entity(run, Hill, "lvl_hill", 100, 200, entity_id=1)
    flower = _add_entity(run, Flower, "lvl_flower", 120, 100, entity_id=2)
    view = _make_game_view(run, _make_unique_sprite_manager())

    view.update(0.0)

    hill_widget = view._entity_widgets[hill.id]
    flower_widget = view._entity_widgets[flower.id]
    assert view.children.index(hill_widget) == view.children.index(view.hero) + 1
    assert view.children.index(flower_widget) < view.children.index(view.hero)


def test_entity_registry_types_and_hints_consistent():
    """Every registered entity type has a hint title and description."""
    for entity_type in ENTITY_TYPES:
        title, description = hint_text(entity_type)
        assert title and description


def test_entity_hints_follow_active_locale():
    """Entity hint text is translated when shown, not frozen at import time."""
    from quick_herbalist import localization

    english_hints = {entity_type: hint_text(entity_type) for entity_type in ENTITY_TYPES}
    original_catalog = localization._catalog
    try:
        localization.initialize_locale("cs")
        czech_hints = {entity_type: hint_text(entity_type) for entity_type in ENTITY_TYPES}
    finally:
        localization._catalog = original_catalog
    for entity_type in ENTITY_TYPES:
        assert czech_hints[entity_type][0] and czech_hints[entity_type][1]
        assert czech_hints[entity_type] != english_hints[entity_type]
    assert czech_hints["flower"][0] == "Květiny"
    assert "Květiny jsou sbíratelné." in czech_hints["flower"][1]


def test_game_view_hud_shows_character_and_level():
    """The HUD receives the character name and level number from the view."""
    view = _make_game_view(character_name="herb", level_number=2)
    assert "herb" in view.hud.char_label.text
    assert "2" in view.hud.char_label.text


# --- Hint box visuals and input ---


def test_fight_hint_text_is_short_and_localized_at_call_time():
    """The first-time fight hint has short lines and follows the active locale."""
    from quick_herbalist import localization

    title, description = fight_hint_text()
    assert title
    lines = description.splitlines()
    assert 1 < len(lines) <= 4
    assert all(len(line) <= 35 for line in lines)

    original_catalog = localization._catalog
    try:
        localization.initialize_locale("cs")
        cs_title, cs_description = fight_hint_text()
    finally:
        localization._catalog = original_catalog
    assert cs_title == "Souboj"
    assert "Poraz nepřítele." in cs_description


def test_potions_hint_text_lists_brewing_steps_and_localizes():
    """First-time potions hint explains brewing, removal, and run slots."""
    from quick_herbalist import localization

    title, description = potions_hint_text()
    assert title == "Brewing Potions"
    assert len(description.splitlines()) == 5
    assert "spoon" in description
    assert "remove" in description
    assert "3 potions" in description

    original_catalog = localization._catalog
    try:
        localization.initialize_locale("cs")
        cs_title, cs_description = potions_hint_text()
    finally:
        localization._catalog = original_catalog
    assert cs_title == "Vaření lektvarů"
    assert cs_description != description


def test_hint_box_has_solid_background():
    """Hint box must paint a solid background covering the whole box rect."""
    box = HintBox(_make_sprite_manager(), "stone_sprite", "Stone", "desc", on_close=lambda: None)
    assert box.bg_rect == box.box_rect
    assert _BG[3] == 1.0


def test_hint_box_labels_wrap_within_box():
    """Hint labels set text_size inside the box so long text wraps instead of overflowing."""
    box = HintBox(
        _make_sprite_manager(), "stone_sprite", "Stone", "long " * 40, on_close=lambda: None
    )
    labels = [child for child in box.children if child.text_size == child.size]
    assert len(labels) == 2
    for label in labels:
        assert label.text_size == label.size
        assert label.text_size[0] < box.box_rect[2]


@pytest.mark.parametrize(
    ("pos_factory", "id_name"),
    [
        (lambda box: (10, 10), "outside_box"),
        (lambda box: (box.box_rect[0] + 50, box.box_rect[1] + 50), "inside_box"),
    ],
)
def test_hint_box_non_close_touch_swallowed(pos_factory, id_name):
    """A touch outside or inside the box is consumed without dismissing."""
    from types import SimpleNamespace

    closed = []
    box = HintBox(
        _make_sprite_manager(), "stone_sprite", "Stone", "desc", on_close=lambda: closed.append(1)
    )
    assert box.on_touch_down(SimpleNamespace(pos=pos_factory(box))) is True
    assert closed == []


def test_hint_box_closes_on_cross_touch():
    """A touch of the cross button in the upper-right corner dismisses the hint."""
    from types import SimpleNamespace

    closed = []
    box = HintBox(
        _make_sprite_manager(), "stone_sprite", "Stone", "desc", on_close=lambda: closed.append(1)
    )
    cx, cy = box.close_rect[0] + 10, box.close_rect[1] + 10
    assert box.on_touch_down(SimpleNamespace(pos=(cx, cy))) is True
    assert len(closed) == 1


def test_game_view_opens_hint_box_and_swallows_gameplay_keys():
    """A due hint opens a HintBox; non-close keys are swallowed while open."""
    run = _make_run(_level(background="lvl_bg"), hints_enabled=True)
    _add_entity(run, Stone, "lvl_stone", SCREEN_W - HINT_TRIGGER_DEPTH, 10)
    view = _make_game_view(run)

    view.update(0.0)
    assert view.hint_active is True
    assert view._hint_box is not None
    assert view._hint_box in view.children

    assert view.on_keyboard_down("w") is True
    assert run.moving_up is False
    assert view.hint_active is True


@pytest.mark.parametrize("close_key", ["spacebar", "escape"], ids=["spacebar", "esc_key"])
def test_keyboard_closes_hint_box(close_key):
    """Esc/Enter/Space dismiss the open hint box."""
    run = _make_run(_level(background="lvl_bg"), hints_enabled=True)
    _add_entity(run, Stone, "lvl_stone", SCREEN_W - HINT_TRIGGER_DEPTH, 10)
    view = _make_game_view(run)
    view.update(0.0)
    assert view.hint_active is True

    assert view.on_keyboard_down(close_key) is True
    assert view.hint_active is False
    assert view._hint_box is None


def test_key_release_during_hint_stops_hero_after_dismiss():
    """Releasing a held key while a hint is open must not leave the hero moving."""
    run = _make_run(_level(background="lvl_bg"), hints_enabled=True)
    _add_entity(run, Stone, "lvl_stone", SCREEN_W - HINT_TRIGGER_DEPTH, 10)
    view = _make_game_view(run)
    view.on_keyboard_down("down")
    view.update(0.0)
    assert view.hint_active is True

    view.on_keyboard_up("down")
    view.on_keyboard_down("escape")
    assert view.hint_active is False
    assert run.moving_down is False


def test_same_frame_hint_batch_opens_next_box_after_dismiss():
    """Two due hints show one box each, in sequence, then resume."""
    run = _make_run(_level(background="lvl_bg"), hints_enabled=True)
    _add_entity(run, Stone, "lvl_stone", SCREEN_W - HINT_TRIGGER_DEPTH, 10, entity_id=1)
    _add_entity(run, Hill, "lvl_hill", SCREEN_W - HINT_TRIGGER_DEPTH, 200, entity_id=2)
    view = _make_game_view(run)

    view.update(0.0)
    assert run.active_hint == HintDue("stone", "lvl_stone")

    view.on_keyboard_down("escape")
    assert run.active_hint == HintDue("hill", "lvl_hill")
    assert view.hint_active is True

    view.on_keyboard_down("escape")
    assert view.hint_active is False


def test_closing_hint_box_detaches_it_from_view():
    """Dismissing a hint box removes it from the view so its Sprite stops."""
    manager = _make_unique_sprite_manager()
    run = _make_run(_level(background="lvl_bg"), hints_enabled=True)
    _add_entity(run, Stone, "lvl_stone", SCREEN_W - HINT_TRIGGER_DEPTH, 10)
    view = _make_game_view(run, manager)
    view.update(0.0)
    box = view._hint_box
    view.on_keyboard_down("escape")
    assert box not in view.children
    assert view._hint_box is None


def test_stop_game_closes_open_hint():
    """Leaving the run clears any open hint box and its queue."""
    run = _make_run(_level(background="lvl_bg"), hints_enabled=True)
    _add_entity(run, Stone, "lvl_stone", SCREEN_W - HINT_TRIGGER_DEPTH, 10, entity_id=1)
    _add_entity(run, Hill, "lvl_hill", SCREEN_W - HINT_TRIGGER_DEPTH, 200, entity_id=2)
    view = _make_game_view(run)
    view.update(0.0)

    view.stop_game()

    assert view.hint_active is False
    assert run.hint_queue == []
    assert view._hint_box is None


def test_update_skipped_while_hint_open():
    """The run is fully paused while a hint box is on screen."""
    run = _make_run(_level(background="lvl_bg"), hints_enabled=True)
    stone = _add_entity(run, Stone, "lvl_stone", SCREEN_W - HINT_TRIGGER_DEPTH, 10)
    view = _make_game_view(run)
    view.update(0.0)
    x_before = stone.x

    view.update(1.0)

    assert stone.x == x_before
    assert view.hint_active is True


def test_game_view_touch_goes_to_child_first():
    """GameView.on_touch_down lets a child consume the touch before movement.

    Regression: without super() the child subtree (HintBox included) is
    starved of touches, because Kivy dispatches to children only inside
    Widget.on_touch_down.
    """
    from types import SimpleNamespace

    view = _make_game_view()
    received = []

    class SwallowingChild(RealWidget):
        """Child widget that consumes touches and records them."""

        def on_touch_down(self, touch):
            """Consume the touch and record its position."""
            received.append(touch.pos)
            return True

    view.add_widget(SwallowingChild())
    touch = SimpleNamespace(pos=(42, 42), y=42)
    assert view.on_touch_down(touch) is True
    assert received == [(42, 42)]
    assert view.run.touch_active is False


def test_game_view_touch_still_moves_without_child():
    """With no consuming child, GameView forwards the touch to the run."""
    from types import SimpleNamespace

    view = _make_game_view()
    view.children.clear()
    touch = SimpleNamespace(pos=(7, 33), y=33)
    assert view.on_touch_down(touch) is True
    assert view.run.touch_active is True
    assert view.run.target_y == 33


# --- HUD, effects, keyboard, and event forwarding ---


def test_hud_labels_added_as_children():
    """All four HUD labels must be added as children of the hud widget."""
    hud = GameHud()
    assert len(hud.children) == 4
    assert hud.score_label in hud.children
    assert hud.distance_label in hud.children
    assert hud.effect_label in hud.children
    assert hud.char_label in hud.children


def test_effect_label_shows_name_and_whole_seconds():
    """The HUD label lists each active effect with remaining seconds rounded up."""
    run = _make_run(recipes=[_make_magnet_recipe()])
    view = _make_game_view(run)
    run.active_effects = [ActiveEffect("potion_magnetism", 12.5, None)]

    view.update(0.5)

    assert [effect.remaining for effect in run.active_effects] == [12.0]
    assert view.hud.effect_label.text == "potion_magnetism_name 12"


def test_effect_expires_and_label_cleared():
    """An expired effect is removed from the run and the HUD label empties."""
    run = _make_run()
    view = _make_game_view(run)
    run.active_effects = [ActiveEffect("potion_magnetism", 0.5, None)]

    view.update(1.0)

    assert run.active_effects == []
    assert view.hud.effect_label.text == ""


def test_keyboard_slot_key_uses_run_slot_and_forwards_event():
    """Pressing a slot key uses the run slot and notifies the event handler."""
    received = []
    run = _make_run(
        recipes=[_make_magnet_recipe()],
        loadout=["potion_magnetism", None, None],
    )
    view = _make_game_view(run, on_events=received.append)

    assert view.on_keyboard_down("1") is True
    assert run.active_effects[0].potion_id == "potion_magnetism"
    assert received[-1].slot_used == (0, "potion_magnetism")
    assert view.hud.effect_label.text.startswith("potion_magnetism_name 30")


def test_keyboard_movement_keys_map_to_run():
    """Movement key down/up sets and clears the run movement flags."""
    run = _make_run()
    view = _make_game_view(run)
    assert view.on_keyboard_up("up") is True
    assert view.on_keyboard_down("up") is True
    assert run.moving_up is True
    assert view.on_keyboard_up("up") is True
    assert run.moving_up is False
    assert view.on_keyboard_down("s") is True
    assert run.moving_down is True
    assert view.on_keyboard_up("s") is True
    assert run.moving_down is False


def test_start_game_schedules_update_interval():
    """start_game schedules only the 60 Hz view update loop."""
    view = _make_game_view()
    kivy_clock_module.Clock.reset_mock()
    view.start_game()
    assert view.active is True
    kivy_clock_module.Clock.schedule_interval.assert_called_once_with(view.update, 1.0 / 60)


def test_stop_game_unschedules_update():
    """stop_game stops the update loop and marks the view inactive."""
    view = _make_game_view()
    kivy_clock_module.Clock.reset_mock()
    view.stop_game()
    assert view.active is False
    kivy_clock_module.Clock.unschedule.assert_called_once_with(view.update)


def test_collect_hit_plays_collecting_animation_once():
    """Collecting a flower plays the collecting animation and removes the widget."""
    manager, hero, collect = _make_collect_manager()
    run = _make_run()
    flower = _add_entity(run, Flower, "lvl_flower", run.hero.x, run.hero.y)
    view = _make_game_view(run, manager)
    kivy_clock_module.Clock.reset_mock()

    view.update(0.0)

    assert run.score == 1
    assert view.hero.sprite is collect
    assert flower.id not in view._entity_widgets
    manager.get.assert_any_call("collecting_sprite")


def test_culled_entity_sprite_is_removed_from_view():
    """An off-screen entity's Sprite widget is detached from the view."""
    manager = _make_unique_sprite_manager()
    run = _make_run()
    flower = _add_entity(run, Flower, "lvl_flower", 0, 10)
    view = _make_game_view(run, manager)
    view.update(0.0)
    widget = view._entity_widgets[flower.id]
    flower.x = -100

    view.update(0.0)

    assert flower.id not in view._entity_widgets
    assert widget not in view.children


def test_stop_game_cancels_pending_collect_return():
    """stop_game cancels a pending collect swap-back (win/game-over/quit)."""
    manager, hero, collect = _make_collect_manager()
    view = _make_game_view(_make_run(), manager)
    kivy_clock_module.Clock.reset_mock()
    view.hero.play_collect()
    event = view.hero._collect_return_event

    view.stop_game()

    kivy_clock_module.Clock.unschedule.assert_any_call(event)
    assert view.hero._collect_return_event is None


def test_game_view_pause_and_resume_keep_run_state():
    """Pausing stops the loop without changing the run; resuming restarts it."""
    run = _make_run()
    run.distance = 42.0
    view = _make_game_view(run)
    view.start_game()
    kivy_clock_module.Clock.reset_mock()

    view.pause_game()

    assert view.active is False
    kivy_clock_module.Clock.unschedule.assert_called_once_with(view.update)
    assert view.run.distance == 42.0
    kivy_clock_module.Clock.reset_mock()

    view.resume_game()

    assert view.active is True
    kivy_clock_module.Clock.schedule_interval.assert_called_once_with(view.update, 1.0 / 60)


def test_game_view_outcome_stops_loop_and_notifies_handler():
    """A run outcome stops the scene loop and reaches the event handler."""
    received = []
    run = _make_run(_level(entities=(), distance=0.1))
    view = _make_game_view(run, on_events=received.append)
    view.start_game()
    kivy_clock_module.Clock.reset_mock()

    view.update(1.0)

    assert received[-1].outcome.result == Outcome.WON
    assert view.active is False
    kivy_clock_module.Clock.unschedule.assert_called_once_with(view.update)


def test_game_view_play_cheer_swaps_hero_sprite():
    """play_cheer delegates the win visual to the Player widget."""
    manager, _hero, cheer = _make_cheer_manager()
    view = _make_game_view(_make_run(), manager)
    view.play_cheer()
    assert view.hero.sprite is cheer


# --- Player and Background visual widgets ---


def test_player_play_cheer_swaps_sprite_and_keeps_geometry():
    """The cheer swaps the child sprite without moving or resizing the hero."""
    manager, hero, cheer = _make_cheer_manager()
    player = Player(manager)
    pos, size = player.pos, player.size

    player.play_cheer()

    assert player.sprite is cheer
    assert hero not in player.children
    assert cheer in player.children
    assert player.pos == pos
    assert player.size == size
    assert cheer.pos == pos
    assert cheer.size == size


def test_player_play_collect_swaps_sprite_and_keeps_geometry():
    """The pick swaps the child sprite without moving or resizing the hero."""
    manager, hero, collect = _make_collect_manager()
    player = Player(manager)
    pos, size = player.pos, player.size
    kivy_clock_module.Clock.reset_mock()

    player.play_collect()

    assert player.sprite is collect
    assert hero not in player.children
    assert collect in player.children
    assert player.pos == pos
    assert player.size == size
    assert collect.pos == pos
    assert collect.size == size
    callback, delay = kivy_clock_module.Clock.schedule_once.call_args.args
    assert delay == 0.6
    assert callback == player._return_to_run


def test_play_collect_return_swaps_back_to_run_sprite():
    """After one loop the hero returns to the run animation, stopping collect."""
    manager, hero, collect = _make_collect_manager()
    player = Player(manager)
    player.play_collect()
    callback = kivy_clock_module.Clock.schedule_once.call_args.args[0]
    kivy_clock_module.Clock.reset_mock()

    callback(None)

    assert player.sprite is hero
    assert hero in player.children
    assert collect not in player.children
    assert player._collect_return_event is None
    kivy_clock_module.Clock.schedule_once.assert_not_called()


def test_play_collect_repick_cancels_previous_return():
    """Re-picking mid-animation cancels the pending return and restarts."""
    manager, hero, collect = _make_collect_manager()
    player = Player(manager)
    player.play_collect()
    first = player._collect_return_event
    kivy_clock_module.Clock.reset_mock()

    player.play_collect()

    assert player.sprite is collect
    kivy_clock_module.Clock.unschedule.assert_called_once_with(first)
    kivy_clock_module.Clock.schedule_once.assert_called_once()


def test_play_cheer_detaches_outgoing_hero_sprite():
    """The hero->cheer swap removes the outgoing hero sprite from the player tree."""
    manager, hero, _cheer = _make_cheer_manager()
    player = Player(manager)
    player.play_cheer()
    assert hero not in player.children


def test_cracking_land_builds_tile_column_on_left_edge():
    """Cracking land fills screen height with 64x64 animated tiles at x=0."""
    manager = _make_unique_sprite_manager()

    land = CrackingLand(manager)

    assert len(land.tiles) == 10
    for row, tile in enumerate(land.tiles):
        assert tile.pos == (0, row * 64)
        assert tile.size == (64, 64)
        assert tile in land.children
    assert [call.args[0] for call in manager.get.call_args_list] == ["cracking_sprite"] * 10


def test_background_uses_tile_texture_without_attaching_sprite():
    """Background keeps only the tile texture; the tile sprite stays unattached."""
    manager = _make_sprite_manager()
    background = Background(manager, "lvl_bg")
    manager.get.assert_called_once_with("lvl_bg")
    assert manager.get.return_value not in background.children
