"""Tests for menu screen navigation and the game menu hub label."""

import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, call

import pytest

# Setup mocks for Kivy BEFORE importing anything that uses it
kivy_module = types.ModuleType("kivy")
kivy_app_module = types.ModuleType("kivy.app")
kivy_core_module = types.ModuleType("kivy.core")
kivy_window_module = types.ModuleType("kivy.core.window")
kivy_lang_module = types.ModuleType("kivy.lang")
kivy_factory_module = types.ModuleType("kivy.factory")
kivy_uix_module = types.ModuleType("kivy.uix")
kivy_button_module = types.ModuleType("kivy.uix.button")
kivy_boxlayout_module = types.ModuleType("kivy.uix.boxlayout")
kivy_screenmanager_module = types.ModuleType("kivy.uix.screenmanager")


class FakeScreen:
    """Stand-in for Kivy Screen allowing subclassing in tests."""

    def __init__(self, **kwargs):
        self.manager = MagicMock()
        self.ids = MagicMock()
        self._keyboard = None
        self.widgets = []

    def add_widget(self, widget):
        """Mirror Kivy Screen: track added widgets."""
        self.widgets.append(widget)

    def remove_widget(self, widget):
        """Mirror Kivy Screen: accept widget removal without tracking."""
        if widget in self.widgets:
            self.widgets.remove(widget)


kivy_app_module.App = MagicMock()
kivy_window_module.Window = MagicMock()
kivy_lang_module.Builder = MagicMock()
kivy_factory_module.Factory = MagicMock()
kivy_button_module.Button = MagicMock()
kivy_button_module.Button.side_effect = lambda **kwargs: MagicMock()
kivy_boxlayout_module.BoxLayout = MagicMock()
kivy_screenmanager_module.Screen = FakeScreen

sys.modules["kivy"] = kivy_module
sys.modules["kivy.app"] = kivy_app_module
sys.modules["kivy.core"] = kivy_core_module
sys.modules["kivy.core.window"] = kivy_window_module
sys.modules["kivy.lang"] = kivy_lang_module
sys.modules["kivy.factory"] = kivy_factory_module
sys.modules["kivy.uix"] = kivy_uix_module
sys.modules["kivy.uix.button"] = kivy_button_module
sys.modules["kivy.uix.screenmanager"] = kivy_screenmanager_module

kivy_module.app = kivy_app_module
kivy_module.core = kivy_core_module
kivy_module.lang = kivy_lang_module
kivy_module.factory = kivy_factory_module
kivy_module.uix = kivy_uix_module
kivy_core_module.window = kivy_window_module
kivy_uix_module.button = kivy_button_module
kivy_uix_module.boxlayout = kivy_boxlayout_module
kivy_uix_module.screenmanager = kivy_screenmanager_module

# game_scene import needs these kivy modules stubbed too
kivy_uix_widget_module = types.ModuleType("kivy.uix.widget")
kivy_uix_label_module = types.ModuleType("kivy.uix.label")
kivy_uix_floatlayout_module = types.ModuleType("kivy.uix.floatlayout")
kivy_uix_image_module = types.ModuleType("kivy.uix.image")
kivy_clock_module = types.ModuleType("kivy.clock")
kivy_graphics_module = types.ModuleType("kivy.graphics")


class FakeCanvas:
    """Context-manager stand-in for a Kivy canvas."""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class RealWidget:
    """Minimal Widget stand-in for game_scene inheritance."""

    def __init__(self, **kwargs):
        self.size = (100, 100)
        self.pos = (0, 0)
        self.children = []
        self.canvas = FakeCanvas()

    def add_widget(self, widget, *args, **kwargs):
        index = kwargs.get("index", args[0] if args else 0)
        self.children.insert(index, widget)

    def remove_widget(self, widget, *args, **kwargs):
        if widget in self.children:
            self.children.remove(widget)

    def clear_widgets(self):
        self.children = []

    def bind(self, **kwargs):
        return None

    def collide_point(self, x, y):
        return False

    def on_touch_down(self, touch):
        return False

    def on_touch_move(self, touch):
        return False

    def on_touch_up(self, touch):
        return False


kivy_uix_widget_module.Widget = RealWidget
kivy_uix_floatlayout_module.FloatLayout = RealWidget
kivy_uix_image_module.Image = RealWidget
kivy_uix_label_module.Label = MagicMock()
kivy_clock_module.Clock = MagicMock()
kivy_graphics_module.Color = MagicMock()
kivy_graphics_module.Rectangle = MagicMock()
kivy_graphics_module.Line = MagicMock()

sys.modules["kivy.uix.boxlayout"] = kivy_boxlayout_module
sys.modules["kivy.uix.widget"] = kivy_uix_widget_module
sys.modules["kivy.uix.label"] = kivy_uix_label_module
sys.modules["kivy.uix.floatlayout"] = kivy_uix_floatlayout_module
sys.modules["kivy.uix.image"] = kivy_uix_image_module
sys.modules["kivy.clock"] = kivy_clock_module
sys.modules["kivy.graphics"] = kivy_graphics_module
kivy_uix_module.widget = kivy_uix_widget_module
kivy_uix_module.label = kivy_uix_label_module
kivy_uix_module.floatlayout = kivy_uix_floatlayout_module
kivy_uix_module.image = kivy_uix_image_module
kivy_module.clock = kivy_clock_module
kivy_module.graphics = kivy_graphics_module

# Import the code under test
from quick_herbalist.potions import BrewOutcome, BrewResult, Recipe  # noqa: E402
from quick_herbalist.screens import (  # noqa: E402
    FightScreen,
    GameMenuScreen,
    GameOverScreen,
    GameWonScreen,
    GreenhouseScreen,
    GymScreen,
    MenuScreen,
    NewCharacterScreen,
    PotionsScreen,
)


def _make_app(next_level=1):
    """Build a fake running app with a profile manager."""
    app = MagicMock()
    app.profile_manager.next_level_number.return_value = next_level
    app.profile_manager.playable_level_numbers.return_value = list(range(1, next_level + 1))
    app.levels = [1, 2, 3]
    kivy_app_module.App.get_running_app.return_value = app
    return app


def test_game_menu_builds_button_per_playable_level():
    """Hub must show one Start Level button per playable level."""
    app = _make_app(next_level=3)
    kivy_button_module.Button.reset_mock()

    screen = GameMenuScreen()
    screen.on_pre_enter()

    assert app.profile_manager.playable_level_numbers.call_args == call(max_levels=3)
    texts = [c.kwargs["text"] for c in kivy_button_module.Button.call_args_list]
    assert texts == ["Start Level 1", "Start Level 2", "Start Level 3"]
    assert screen.ids.level_buttons.add_widget.call_count == 3


def test_game_menu_level_button_starts_chosen_level():
    """Pressing a level button must store the level and open the game."""
    app = _make_app(next_level=3)

    screen = GameMenuScreen()
    screen.start_level(2)

    assert app.selected_level_number == 2
    assert screen.manager.current == "game"


def test_game_menu_level_button_release_survives_kivy3_touch_arg():
    """Kivy 3 dispatches on_release as (instance, touch).

    The touch must not be captured by the level closure variable.
    """
    app = _make_app(next_level=2)
    kivy_button_module.Button.reset_mock()

    screen = GameMenuScreen()
    screen.on_pre_enter()

    buttons = [c.args[0] for c in screen.ids.level_buttons.add_widget.call_args_list]
    for expected_level, btn in enumerate(buttons, start=1):
        callback = btn.bind.call_args.kwargs["on_release"]
        callback(btn, object())
        assert app.selected_level_number == expected_level


def test_main_menu_start_goes_to_game_menu():
    """Main menu Start Game must open the game menu hub, not the game."""
    screen = MenuScreen()
    screen.start_game()

    assert screen.manager.current == "game_menu"


def test_main_menu_locale_dropdown_reflects_saved_config():
    """Dropdown shows the saved settings.locale; unset defaults to SYS."""
    app = _make_app()
    app.profile_manager.settings = {"locale": "cs"}

    screen = MenuScreen()
    screen.on_pre_enter()

    assert screen.ids.locale_options.value == "CS"

    app.profile_manager.settings = {}
    screen.on_pre_enter()
    assert screen.ids.locale_options.value == "SYS"


def test_main_menu_locale_selection_persists_and_hints_restart():
    """Selecting a locale saves settings.locale immediately and shows the hint."""
    app = _make_app()
    app.profile_manager.settings = {"locale": "system"}
    app.profile_manager.save_config.reset_mock()

    screen = MenuScreen()
    screen.on_pre_enter()
    screen.ids.locale_options.value = "CS"
    screen._on_locale_selected()

    assert app.profile_manager.settings["locale"] == "cs"
    app.profile_manager.save_config.assert_called_once_with()
    assert screen.ids.locale_hint_lbl.text == "Restart the game to apply language changes."


def test_main_menu_locale_reselect_same_value_skips_save_and_hint():
    """Picking the already saved locale must not save or show the restart hint."""
    app = _make_app()
    app.profile_manager.settings = {"locale": "cs"}
    app.profile_manager.save_config.reset_mock()

    screen = MenuScreen()
    screen.on_pre_enter()
    screen.ids.locale_options.value = "CS"
    screen._on_locale_selected()

    assert app.profile_manager.settings["locale"] == "cs"
    app.profile_manager.save_config.assert_not_called()
    assert screen.ids.locale_hint_lbl.text == ""


def test_main_menu_locale_select_default_system_skips_save_and_hint():
    """Picking SYS when locale is unset is a no-op."""
    app = _make_app()
    app.profile_manager.settings = {}
    app.profile_manager.save_config.reset_mock()

    screen = MenuScreen()
    screen.on_pre_enter()
    screen.ids.locale_options.value = "SYS"
    screen._on_locale_selected()

    assert "locale" not in app.profile_manager.settings
    app.profile_manager.save_config.assert_not_called()
    assert screen.ids.locale_hint_lbl.text == ""


def test_option_menu_header_open_and_option_select_commits_value():
    """Header release opens the option list; a pick commits value and fires on_select."""
    from quick_herbalist.screens.widgets import OptionMenu

    menu = OptionMenu(options=["EN", "CS", "SYS"], font_size=18)
    touch = MagicMock()
    touch.pos = (10, 20)

    menu._on_header_release(menu._header, touch)
    assert len(menu._dropdown) == 2

    menu.dispatch = MagicMock()
    menu._select_option("CS")

    assert menu.value == "CS"
    assert menu._header.text == "CS"
    assert menu._dropdown == []
    menu.dispatch.assert_called_once_with("on_select")


def test_option_menu_catcher_touch_closes_dropdown():
    """Kivy binds on_touch_down as (instance, touch); catcher must accept both."""
    from quick_herbalist.screens.widgets import OptionMenu

    menu = OptionMenu(options=["EN", "CS", "SYS"])
    touch = MagicMock()
    touch.pos = (10, 20)
    menu._on_header_release(menu._header, touch)
    assert len(menu._dropdown) == 2

    handled = menu._on_catcher_touch(MagicMock(), touch)

    assert handled is True
    assert menu._dropdown == []


def test_option_menu_value_sets_header_text():
    """The value property keeps the header label in sync."""
    from quick_herbalist.screens.widgets import OptionMenu

    menu = OptionMenu(options=["EN", "CS", "SYS"])
    menu.value = "CS"

    assert menu.value == "CS"
    assert menu._header.text == "CS"


def test_game_menu_s_key_starts_run():
    """Pressing 's' on the hub must go straight into the game at the next level."""
    app = _make_app(next_level=3)

    screen = GameMenuScreen()

    handled = screen._on_keyboard_down(MagicMock(), (0, "s"), "s", set())

    assert handled is True
    assert app.selected_level_number == 3
    assert screen.manager.current == "game"


@pytest.mark.parametrize("screen_cls", [PotionsScreen, GreenhouseScreen])
def test_potions_greenhouse_back_goes_to_game_menu(screen_cls):
    """Potions/greenhouse screen back/escape must return to the hub."""
    screen = screen_cls()

    screen.on_back()

    assert screen.manager.current == "game_menu"


def test_greenhouse_back_button_labeled_game_menu():
    """Greenhouse back button must say 'Back to Game Menu'."""
    screen = GreenhouseScreen()
    screen.on_pre_enter()

    assert screen.ids.back_btn.text == "Back to Game Menu"


def test_new_character_hints_checkbox_has_description():
    """New-character hints checkbox must be accompanied by a description label."""
    _make_app()
    screen = NewCharacterScreen()
    screen.on_pre_enter()

    assert screen.ids.hints_checkbox.text == "Show in-game hints"
    assert screen.ids.hints_desc.text == (
        "Tutorial popups shown the first time you encounter each game entity."
    )


@pytest.mark.parametrize(
    ("next_level", "selected", "expected"),
    [
        (3, 2, 3),  # picks the level after the one just played
        (4, 1, 2),  # all levels finished: follows the re-run level, not the last
        (4, 3, 3),  # clamps at the last level
    ],
)
def test_game_won_next_level_starts_expected_level(next_level, selected, expected):
    """Win-screen 'Next Level' button must pick the correct follow-up level."""
    app = _make_app(next_level=next_level)
    app.selected_level_number = selected

    screen = GameWonScreen()
    screen.restart_game()

    assert app.selected_level_number == expected
    assert screen.manager.current == "game"


def test_game_won_renders_row_per_flower_type():
    """Win screen must resolve the sprite of every collected flower type."""
    app = _make_app(next_level=2)
    app.sprite_manager.get.reset_mock()

    screen = GameWonScreen()
    screen.harvest = {"dandelion_sprite": 5, "bluebell_sprite": 3}
    screen.on_pre_enter()

    assert app.sprite_manager.get.call_args_list == [
        call("dandelion_sprite"),
        call("bluebell_sprite"),
    ]


def test_game_won_rerender_clears_previous_harvest_rows():
    """Re-rendering the harvest clears the previous rows, detaching old Sprites."""
    _make_app(next_level=2)
    screen = GameWonScreen()
    screen.harvest = {"dandelion_sprite": 1}
    screen.on_pre_enter()
    screen.on_pre_enter()

    assert screen.ids.harvest_box.clear_widgets.call_count == 2


@pytest.mark.parametrize("screen_cls", [GameWonScreen, GameOverScreen])
def test_end_screens_menu_goes_to_game_menu(screen_cls):
    """Win/game-over 'Game Menu' button must return to the hub."""
    screen = screen_cls()

    screen.goto_menu()

    assert screen.manager.current == "game_menu"


@pytest.mark.parametrize(
    ("screen_cls", "prepare"),
    [
        (GameWonScreen, lambda s: setattr(s, "harvest", {})),
        (GameOverScreen, lambda s: None),
    ],
    ids=["game_won", "game_over"],
)
def test_end_screens_menu_button_labeled_game_menu(screen_cls, prepare):
    """Win/game-over hub button must say 'Game Menu', not 'Main Menu'."""
    _make_app(next_level=2)
    screen = screen_cls()
    prepare(screen)
    screen.on_pre_enter()

    assert screen.ids.menu_btn.text == "Game Menu"


def _recipe(recipe_id="potion_magnetism", ingredients=None):
    """Build a recipe for screen tests."""
    return Recipe(
        id=recipe_id,
        name_key=f"{recipe_id}_name",
        description_key=f"{recipe_id}_description",
        ingredients=ingredients or {"dandelion_sprite": 2, "bluebell_sprite": 1},
        duration_seconds=30,
    )


def _setup_potions_app(recipes, inventory=None, cauldron=None, potions=None, loadout=None):
    """Build a fake running app wired for the potions screen."""
    app = _make_app()
    app.recipes = recipes
    pm = app.profile_manager
    pm.get_inventory.return_value = inventory or {}
    pm.get_cauldron.return_value = cauldron or {}
    pm.get_potions.return_value = potions or {}
    pm.get_potion_count.side_effect = lambda p: (potions or {}).get(p, 0)
    pm.get_run_loadout.return_value = loadout or [None, None, None]
    app.sprite_manager.names.return_value = set(inventory or {}) | set(cauldron or {})
    app.sprite_manager.get.side_effect = _make_sprite_mock
    return app


def _make_sprite_mock(name):
    """Fake AnimatedSprite carrying the frame-image path the drag proxy needs."""
    from quick_herbalist.core.config_parser import get_asset_path

    sprite = MagicMock()
    frame = MagicMock()
    frame.path = get_asset_path(f"{name}.png")
    sprite.frames_data = [frame]
    return sprite


def test_potions_screen_brew_success_shows_brewed_recipe():
    """Brewing delegates to the one profile brew operation and shows the potion name."""
    recipe = _recipe()
    app = _setup_potions_app([recipe], cauldron={"dandelion_sprite": 2, "bluebell_sprite": 1})
    app.profile_manager.brew.return_value = BrewResult(BrewOutcome.BREWED, recipe)

    screen = PotionsScreen()
    screen.on_pre_enter()
    screen._on_brew()

    app.profile_manager.brew.assert_called_once_with([recipe])
    app.profile_manager.add_potion.assert_not_called()
    app.profile_manager.clear_cauldron.assert_not_called()
    assert screen.ids.message_lbl.text == "Brewed: potion_magnetism_name"


@pytest.mark.parametrize(
    ("outcome", "message"),
    [
        (BrewOutcome.WASTED, "Ingredients wasted"),
        (BrewOutcome.EMPTY, "Cauldron is empty"),
    ],
    ids=["no_match", "empty_cauldron"],
)
def test_potions_screen_brew_failure_outcomes(outcome, message):
    """Brewing reports wasted or empty outcomes without touching old profile calls."""
    app = _setup_potions_app([_recipe()])
    app.profile_manager.brew.return_value = BrewResult(outcome)

    screen = PotionsScreen()
    screen.on_pre_enter()
    screen._on_brew()

    app.profile_manager.brew.assert_called_once_with([_recipe()])
    app.profile_manager.add_potion.assert_not_called()
    app.profile_manager.clear_cauldron.assert_not_called()
    assert screen.ids.message_lbl.text == message


def test_potions_screen_ingredient_drop_moves_to_cauldron():
    """Dropping an ingredient chip commits it into the cauldron."""
    app = _setup_potions_app([_recipe()], inventory={"dandelion_sprite": 2})

    screen = PotionsScreen()
    screen.on_pre_enter()
    screen._on_ingredient_dropped("dandelion_sprite")

    app.profile_manager.move_flower_to_cauldron.assert_called_once_with("dandelion_sprite")


def test_potions_screen_ingredient_chip_click_adds_to_cauldron():
    """A rendered ingredient chip wires a click handler that commits the flower."""
    app = _setup_potions_app([_recipe()], inventory={"dandelion_sprite": 2})

    screen = PotionsScreen()
    screen.on_pre_enter()

    chips = [c.args[0] for c in screen.ids.ingredient_strip.add_widget.call_args_list]
    assert len(chips) == 1
    chip = chips[0]
    assert callable(chip.click_handler)
    chip.click_handler()

    app.profile_manager.move_flower_to_cauldron.assert_called_once_with("dandelion_sprite")


def test_potions_screen_ingredient_chip_has_drag_proxy_image():
    """Each ingredient chip carries a drag-proxy image source so the flower follows the pointer."""
    from quick_herbalist.core.config_parser import get_asset_path

    _setup_potions_app([_recipe()], inventory={"dandelion_sprite": 2})

    screen = PotionsScreen()
    screen.on_pre_enter()

    chips = [c.args[0] for c in screen.ids.ingredient_strip.add_widget.call_args_list]
    assert len(chips) == 1
    assert chips[0].drag_image_source == get_asset_path("dandelion_sprite.png")


def test_potions_screen_cauldron_slot_tap_removes_ingredient():
    """Tapping a cauldron slot returns the ingredient to the inventory."""
    app = _setup_potions_app([_recipe()], cauldron={"dandelion_sprite": 1})

    screen = PotionsScreen()
    screen.on_pre_enter()
    screen._on_cauldron_ingredient_removed("dandelion_sprite")

    app.profile_manager.move_cauldron_ingredient_to_inventory.assert_called_once_with(
        "dandelion_sprite"
    )


def test_potions_screen_ingredient_strip_hides_zero_count():
    """Flowers with count 0 are not shown in the ingredient strip."""
    _setup_potions_app([_recipe()], inventory={"dandelion_sprite": 2, "bluebell_sprite": 0})

    screen = PotionsScreen()
    screen.on_pre_enter()

    assert screen.ids.ingredient_strip.add_widget.call_count == 1


def test_potions_screen_recipe_book_shows_page_and_flips():
    """Recipe book shows the current page and wraps when flipping."""
    recipes = [
        _recipe("potion_a", {"dandelion_sprite": 1}),
        _recipe("potion_b", {"bluebell_sprite": 2}),
    ]
    _setup_potions_app(recipes)

    screen = PotionsScreen()
    screen.on_pre_enter()

    assert screen.ids.recipe_name_lbl.text == "potion_a_name"
    screen._flip_recipe(1)
    assert screen.ids.recipe_name_lbl.text == "potion_b_name"
    screen._flip_recipe(1)
    assert screen.ids.recipe_name_lbl.text == "potion_a_name"
    screen._flip_recipe(-1)
    assert screen.ids.recipe_name_lbl.text == "potion_b_name"


def test_potions_screen_recipe_book_lists_ingredients():
    """Recipe page shows each ingredient with its count and the duration."""
    _setup_potions_app([_recipe()])

    screen = PotionsScreen()
    screen.on_pre_enter()

    assert screen.ids.recipe_ingredients_lbl.text == "Dandelion x2\nBluebell x1"
    assert screen.ids.recipe_duration_lbl.text == "Duration: 30"


def test_potions_screen_potion_click_assigns_first_free_slot():
    """Clicking a potion chip assigns it to the first free run slot."""
    app = _setup_potions_app([_recipe()], potions={"potion_magnetism": 2})

    screen = PotionsScreen()
    screen.on_pre_enter()
    screen._on_potion_clicked("potion_magnetism")

    app.profile_manager.assign_potion_to_slot.assert_called_once_with("potion_magnetism", None)


@pytest.mark.parametrize(
    ("hit_slot", "expected_target"),
    [
        (1, 1),  # chip dropped on a slot targets that slot
        (None, None),  # dropped off every slot: first free slot
    ],
    ids=["on_slot", "miss_fallback"],
)
def test_potions_screen_potion_drop_assignment(hit_slot, expected_target):
    """A dropped potion chip targets the slot under the touch, else the first free."""
    app = _setup_potions_app([_recipe()], potions={"potion_magnetism": 1})

    screen = PotionsScreen()
    screen.on_pre_enter()
    for index, btn in enumerate(screen._slot_buttons):
        btn.collide_point.return_value = index == hit_slot

    touch = MagicMock()
    touch.pos = (5, 5)
    screen._on_potion_dropped("potion_magnetism", touch)

    app.profile_manager.assign_potion_to_slot.assert_called_once_with(
        "potion_magnetism", expected_target
    )


def test_potions_screen_slot_click_releases_potion():
    """Clicking a filled run slot returns the potion to the inventory."""
    app = _setup_potions_app([_recipe()], loadout=["potion_magnetism", None, None])

    screen = PotionsScreen()
    screen.on_pre_enter()
    screen._on_run_slot_clicked(0)

    app.profile_manager.release_run_slot.assert_called_once_with(0)


def test_potions_screen_ingredient_strip_skips_unknown_sprites():
    """Legacy inventory keys without a sprite (e.g. 'flower') are skipped, not crashed on."""
    app = _setup_potions_app(
        [_recipe()], inventory={"dandelion_sprite": 2, "flower": 5, "bluebell_sprite": 1}
    )
    app.sprite_manager.names.return_value = {"dandelion_sprite", "bluebell_sprite"}

    screen = PotionsScreen()
    screen.on_pre_enter()

    assert screen.ids.ingredient_strip.add_widget.call_count == 2
    app.sprite_manager.get.assert_any_call("dandelion_sprite")
    app.sprite_manager.get.assert_any_call("bluebell_sprite")
    assert not any(c.args and c.args[0] == "flower" for c in app.sprite_manager.get.call_args_list)


def test_potions_screen_recipe_book_uses_book_background_image():
    """Recipe book background loads recipes.png stretched over the book panel."""
    from quick_herbalist.core.config_parser import get_asset_path

    _setup_potions_app([_recipe()])

    screen = PotionsScreen()
    screen.on_pre_enter()

    assert screen.ids.book_img.source == get_asset_path("recipes.png")


def test_potions_screen_empty_potion_strip_shows_placeholder():
    """With no potions brewed, the potion strip shows a placeholder label."""
    _setup_potions_app([_recipe()], potions={})

    screen = PotionsScreen()
    screen.on_pre_enter()

    assert screen.ids.potion_strip.add_widget.call_count == 1


def test_potions_screen_ingredient_chip_labels_show_count():
    """Each ingredient chip shows the sprite name with its count like 'name (2x)'"""
    kivy_uix_label_module.Label.reset_mock()
    _setup_potions_app([_recipe()], inventory={"dandelion_sprite": 2})

    screen = PotionsScreen()
    screen.on_pre_enter()

    texts = [c.kwargs.get("text") for c in kivy_uix_label_module.Label.call_args_list]
    assert "Dandelion (2x)" in texts


def test_potions_screen_spoon_uses_spoon_image():
    """Spoon widget and its drag proxy use the spoon.png asset."""
    from quick_herbalist.core.config_parser import get_asset_path

    _setup_potions_app([_recipe()])

    screen = PotionsScreen()
    screen.on_pre_enter()

    assert screen.ids.spoon_img.source == get_asset_path("spoon.png")
    assert screen.ids.spoon.drag_image_source == get_asset_path("spoon.png")


def test_potions_screen_first_entry_shows_and_marks_hint():
    """First potions entry shows the hint and remembers it in the profile."""
    app = _setup_potions_app([_recipe()])
    app.profile_manager.should_show_potions_hint.return_value = True
    screen = PotionsScreen()

    screen.on_enter()

    assert screen.potions_hint_box is not None
    assert screen.potions_hint_box in screen.widgets
    app.profile_manager.mark_potions_hint_seen.assert_called_once_with()
    assert screen._on_keyboard_down(None, (113, "q"), "q", ()) is True
    assert screen.potions_hint_box is not None
    assert screen._on_keyboard_down(None, (27, "escape"), "", ()) is True
    assert screen.potions_hint_box is None


def test_potions_screen_skips_hint_when_already_seen():
    """The potions screen adds no hint when the profile says it was seen."""
    app = _setup_potions_app([_recipe()])
    app.profile_manager.should_show_potions_hint.return_value = False
    screen = PotionsScreen()

    screen.on_enter()

    assert screen.potions_hint_box is None
    app.profile_manager.mark_potions_hint_seen.assert_not_called()


def test_potions_screen_leave_clears_open_hint():
    """Leaving the potions screen removes an open hint overlay."""
    app = _setup_potions_app([_recipe()])
    app.profile_manager.should_show_potions_hint.return_value = True
    screen = PotionsScreen()
    screen.on_enter()

    screen.on_leave()

    assert screen.potions_hint_box is None


def test_potions_screen_cauldron_slot_touch_returns_ingredient():
    """Tapping a rendered cauldron slot moves one ingredient back to inventory."""
    app = _setup_potions_app([_recipe()], cauldron={"dandelion_sprite": 1})
    screen = PotionsScreen()
    screen.on_pre_enter()

    slot = screen.ids.cauldron_grid.add_widget.call_args.args[0]
    slot.collide_point = lambda x, y: True
    touch = MagicMock()
    touch.pos = (5, 5)
    assert slot.on_touch_up(touch) is True
    app.profile_manager.move_cauldron_ingredient_to_inventory.assert_called_once_with(
        "dandelion_sprite"
    )


def test_game_screen_esc_routes_to_hint_not_quit():
    """While a hint box is open, Esc goes to the game view, not the quit screen."""
    from quick_herbalist.screens.game_flow import GameScreen

    screen = GameScreen()
    screen.manager = MagicMock()
    view = MagicMock()
    view.hint_active = True
    view.on_keyboard_down.return_value = True
    screen.game_view = view

    handled = screen._on_keyboard_down(None, (27, "escape"), "", ())

    assert handled is True
    view.on_keyboard_down.assert_called_once_with("escape")
    assert screen.manager.current != "quit"


def test_game_screen_esc_goes_to_quit_without_hint():
    """Without an open hint, Esc keeps the old quit behaviour."""
    from quick_herbalist.screens.game_flow import GameScreen

    screen = GameScreen()
    screen.manager = MagicMock()
    view = MagicMock()
    view.hint_active = False
    screen.game_view = view

    screen._on_keyboard_down(None, (27, "escape"), "", ())

    assert screen.manager.current == "quit"


def test_game_screen_leave_stops_and_detaches_game_view():
    """Leaving the game screen stops the run and removes the view from the tree."""
    from quick_herbalist.screens.game_flow import GameScreen

    screen = GameScreen()
    view = MagicMock()
    screen.game_view = view
    screen.widgets.append(view)

    screen.on_leave()

    view.stop_game.assert_called_once_with()
    assert view not in screen.widgets


def _screen_level(background="lvl_bg"):
    """Build a minimal LevelDefinition for GameScreen entry tests."""
    from quick_herbalist.core.level_config import LevelDefinition

    return LevelDefinition(
        name="level1",
        background=background,
        distance=1000.0,
        start_speed=3.0,
        max_speed=15.0,
        entities=(),
    )


def _setup_game_screen_app():
    """Build a fake app whose sprite manager returns real geometry data."""
    from types import SimpleNamespace

    from quick_herbalist.run import SpriteGeometry

    app = _make_app()
    app.levels = [_screen_level()]
    app.selected_level_number = 1
    app.recipes = []
    app.profile_manager.get_run_loadout.return_value = [None, None, None]
    app.profile_manager.get_fight_stats.return_value = {"reach": 60, "power": 10}
    app.profile_manager.hints_enabled.return_value = True
    app.profile_manager.get_seen_entities.return_value = []
    app.profile_manager.should_show_fight_hint.return_value = False
    app.profile_manager.active_character_name = "herb"
    geometry = SpriteGeometry(region_size=(128, 128), hitbox=(0, 0, 128, 128))
    app.sprite_manager.geometry.side_effect = lambda name: geometry
    app.sprite_manager.get.return_value = MagicMock()
    app.root = SimpleNamespace(current="game", get_screen=MagicMock())
    return app


def test_game_screen_enter_builds_run_and_game_view():
    """GameScreen entry constructs the Kivy-free Run and its GameView adapter."""
    from quick_herbalist.game import scene as game_scene
    from quick_herbalist.game.scene import GameView
    from quick_herbalist.run import Run
    from quick_herbalist.screens.game_flow import GameScreen

    app = _setup_game_screen_app()
    screen = GameScreen()
    game_scene.Clock.reset_mock()
    screen.on_enter()

    assert isinstance(screen.run, Run)
    assert isinstance(screen.game_view, GameView)
    assert screen.game_view.run is screen.run
    assert screen.game_view in screen.widgets
    app.sprite_manager.geometry.assert_called_once_with("hero_sprite")
    game_scene.Clock.schedule_interval.assert_called_once()


def test_game_screen_forwards_hint_and_slot_events_to_profile():
    """Hint triggers and slot uses from the run become profile writes."""
    from quick_herbalist.run import HintDue, RunEvents
    from quick_herbalist.screens.game_flow import GameScreen

    app = _setup_game_screen_app()
    screen = GameScreen()
    events = RunEvents(
        hints_triggered=[HintDue("stone", "lvl_stone")],
        slot_used=(1, "potion_magnetism"),
    )
    screen._on_run_events(events)

    app.profile_manager.mark_entity_seen.assert_called_once_with("stone")
    app.profile_manager.use_run_slot.assert_called_once_with(1)


def test_game_screen_win_saves_profile_then_delays_switch_for_cheer():
    """Win: profile saved immediately, hero cheers, switch waits cheer length."""
    from quick_herbalist.run import Outcome, RunEvents, RunOutcome
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    app.sprite_manager.duration.return_value = 0.9
    screen = game_flow.GameScreen()
    screen.game_view = MagicMock()
    outcome = RunOutcome(
        result=Outcome.WON,
        score=7,
        distance=12.5,
        harvest={"bluebell_sprite": 3},
    )
    game_flow.Clock.reset_mock()

    screen._on_run_events(RunEvents(outcome=outcome))

    app.profile_manager.complete_level.assert_called_once_with()
    app.profile_manager.add_flowers.assert_called_once_with("bluebell_sprite", 3)
    screen.game_view.play_cheer.assert_called_once_with()
    assert app.root.current == "game"
    calls = game_flow.Clock.schedule_once.call_args_list
    assert len(calls) == 1
    callback, delay = calls[0].args
    assert delay == 2.7

    callback(0.0)

    assert app.root.current == "game_won"
    won_screen = app.root.get_screen.return_value
    assert won_screen.score == 7
    assert won_screen.harvest == {"bluebell_sprite": 3}


def test_game_screen_win_switch_noop_when_run_left_during_cheer():
    """Leaving the run mid-cheer must not yank the player to game_won later."""
    from quick_herbalist.run import Outcome, RunEvents, RunOutcome
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    app.sprite_manager.duration.return_value = 0.9
    screen = game_flow.GameScreen()
    screen.game_view = MagicMock()
    outcome = RunOutcome(Outcome.WON, 7, 12.5, {})
    game_flow.Clock.reset_mock()
    screen._on_run_events(RunEvents(outcome=outcome))
    callback = game_flow.Clock.schedule_once.call_args.args[0]

    app.root.current = "quit"
    callback(0.0)

    assert app.root.current == "quit"


def test_game_screen_over_switches_immediately_without_cheer():
    """Game over: no cheer, no delay, and no scheduled switch."""
    from quick_herbalist.run import Outcome, RunEvents, RunOutcome
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    screen = game_flow.GameScreen()
    screen.game_view = MagicMock()
    outcome = RunOutcome(Outcome.LOST, 3, 12.5, {})
    game_flow.Clock.reset_mock()

    screen._on_run_events(RunEvents(outcome=outcome))

    assert app.root.current == "game_over"
    go_screen = app.root.get_screen.return_value
    assert go_screen.score == 3
    assert go_screen.distance == 12.5
    screen.game_view.play_cheer.assert_not_called()
    game_flow.Clock.schedule_once.assert_not_called()


def test_game_screen_leave_cancels_pending_win_switch():
    """Leaving during the cheer cancels the scheduled win screen switch."""
    from quick_herbalist.run import Outcome, RunEvents, RunOutcome
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    app.sprite_manager.duration.return_value = 0.9
    screen = game_flow.GameScreen()
    screen.game_view = MagicMock()
    game_flow.Clock.reset_mock()
    screen._on_run_events(RunEvents(outcome=RunOutcome(Outcome.WON, 1, 1.0, {})))
    scheduled = game_flow.Clock.schedule_once.return_value

    screen.on_leave()

    game_flow.Clock.unschedule.assert_called_once_with(scheduled)
    assert screen._win_switch_event is None


def _kv_button_block(kv_text, button_id):
    """Return the kv block of the Button whose id is button_id."""
    lines = kv_text.splitlines()
    for i, line in enumerate(lines):
        if f"id: {button_id}" in line:
            indent = len(line) - len(line.lstrip())
            block = [line]
            for next_line in lines[i + 1 :]:
                if not next_line.strip():
                    continue
                if len(next_line) - len(next_line.lstrip()) < indent:
                    break
                block.append(next_line)
            return "\n".join(block)
    raise AssertionError(f"Button id {button_id} not found in kv text")


def test_menu_game_over_game_won_buttons_match_game_menu_height():
    """Main menu / game over / game won buttons use fixed 50px height like game menu."""
    kv_dir = Path(__file__).resolve().parents[2] / "src" / "quick_herbalist" / "screens" / "kv"
    expected = {
        "menu.kv": ["start_btn", "new_btn", "load_btn", "quit_btn"],
        "game_over.kv": ["restart_btn", "menu_btn"],
        "game_won.kv": ["restart_btn", "menu_btn"],
    }
    for kv_name, button_ids in expected.items():
        text = (kv_dir / kv_name).read_text(encoding="utf-8")
        for button_id in button_ids:
            block = _kv_button_block(text, button_id)
            assert "height: 50" in block, f"{kv_name} {button_id} missing height: 50"
            assert "size_hint_y: None" in block, f"{kv_name} {button_id} missing size_hint_y: None"
        assert "size_hint_y: 0.15" not in text, f"{kv_name} still uses proportional row height"


def test_game_menu_has_gym_button_and_f_shortcut():
    """Game menu labels the gym button and opens the gym on 'f'."""
    _make_app(next_level=1)
    screen = GameMenuScreen()
    screen.on_pre_enter()

    assert screen.ids.gym_btn.text == "Gym"

    handled = screen._on_keyboard_down(None, (102, "f"), "f", ())

    assert handled is True
    assert screen.manager.current == "gym"


def test_gym_screen_lists_spider_and_starts_fight():
    """Gym prep screen offers only spider and stores the selection."""
    app = _make_app()
    app.selected_gym_enemy = "spider"
    screen = GymScreen()
    screen.on_pre_enter()

    assert screen.ids.title.text == "Gym"
    assert screen.ids.enemy_lbl.text == "Enemy"
    assert screen.ids.enemy_options.options == ["Spider"]
    assert screen.ids.enemy_options.value == "Spider"
    assert screen.ids.start_btn.text == "Start Fight"
    assert screen.ids.back_btn.text == "Back to Game Menu"

    screen.start_fight()

    assert app.selected_gym_enemy == "spider"
    assert screen.manager.current == "fight"


def test_gym_screen_back_returns_to_game_menu():
    """Gym prep back button returns to the game menu hub."""
    _make_app()
    screen = GymScreen()
    screen.on_back()
    assert screen.manager.current == "game_menu"


def test_gym_screen_first_entry_shows_and_marks_fight_hint():
    """First gym entry shows the localized hint and remembers it in the profile."""
    app = _make_app()
    app.profile_manager.should_show_fight_hint.return_value = True
    screen = GymScreen()

    screen.on_enter()

    assert screen.fight_hint_box is not None
    assert screen.fight_hint_box in screen.widgets
    app.profile_manager.mark_fight_hint_seen.assert_called_once_with()
    screen.start_fight = MagicMock()
    assert screen._on_keyboard_down(None, (113, "q"), "q", ()) is True
    assert screen.fight_hint_box is not None
    assert screen._on_keyboard_down(None, (27, "escape"), "", ()) is True
    assert screen.fight_hint_box is None


def test_gym_screen_skips_hint_when_already_seen():
    """The gym screen adds no hint when the profile says it was seen."""
    app = _make_app()
    app.profile_manager.should_show_fight_hint.return_value = False
    screen = GymScreen()

    screen.on_enter()

    assert screen.fight_hint_box is None
    app.profile_manager.mark_fight_hint_seen.assert_not_called()


def test_game_screen_fight_event_pauses_run_and_starts_fight(monkeypatch):
    """A fight_started event swaps the paused run view for a fight view."""
    from quick_herbalist.run import FightDue, RunEvents
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    screen = game_flow.GameScreen()
    screen.run = MagicMock()
    screen.run.loadout = [None, None, None]
    screen.game_view = MagicMock()
    screen.widgets.append(screen.game_view)
    view_cls = MagicMock()
    monkeypatch.setattr(game_flow, "FightView", view_cls)
    monkeypatch.setattr(game_flow, "FightAI", MagicMock())

    screen._on_run_events(RunEvents(fight_started=FightDue("spider", "spider_sprite")))

    screen.game_view.pause_game.assert_called_once_with()
    assert screen.game_view not in screen.widgets
    assert screen.fight_view is view_cls.return_value
    view_cls.return_value.start.assert_called_once_with()
    assert screen.fight_view in screen.widgets
    app.sprite_manager.geometry.assert_any_call("spider_sprite")


def test_game_screen_run_fight_shows_and_marks_hint_when_due(monkeypatch):
    """A first in-run fight requests the fight hint and remembers it in profile."""
    from quick_herbalist.run import FightDue, RunEvents
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    app.profile_manager.should_show_fight_hint.return_value = True
    screen = game_flow.GameScreen()
    screen.run = MagicMock()
    screen.run.loadout = [None, None, None]
    screen.game_view = MagicMock()
    screen.widgets.append(screen.game_view)
    view_cls = MagicMock()
    monkeypatch.setattr(game_flow, "FightView", view_cls)
    monkeypatch.setattr(game_flow, "FightAI", MagicMock())

    screen._on_run_events(RunEvents(fight_started=FightDue("spider", "spider_sprite")))

    assert view_cls.call_args.kwargs["show_hint"] is True
    app.profile_manager.mark_fight_hint_seen.assert_called_once_with()


def test_game_screen_fight_win_resumes_run_and_records_stats(monkeypatch):
    """Winning a run fight records the upgrade and resumes the paused run."""
    from quick_herbalist.fight import FightOutcome
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    screen = game_flow.GameScreen()
    fight_view = MagicMock()
    screen.fight_view = fight_view
    screen.game_view = MagicMock()
    screen.widgets.append(fight_view)

    screen._on_fight_finished(FightOutcome.WON)

    app.profile_manager.record_fight_win.assert_called_once_with()
    fight_view.stop.assert_called_once_with()
    assert fight_view not in screen.widgets
    assert screen.fight_view is None
    assert screen.game_view in screen.widgets
    screen.game_view.resume_game.assert_called_once_with()


def test_game_screen_fight_loss_goes_to_game_over_with_run_stats():
    """Losing a run fight fails the run and shows current score/distance."""
    from quick_herbalist.fight import FightOutcome
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    app.root.current = "game"
    screen = game_flow.GameScreen()
    screen.fight_view = MagicMock()
    screen.game_view = MagicMock()
    screen.run = MagicMock()
    screen.run.score = 5
    screen.run.distance = 12.5
    screen.run.harvest = {"dandelion_sprite": 2}

    screen._on_fight_finished(FightOutcome.LOST)

    app.profile_manager.record_fight_win.assert_not_called()
    assert app.root.current == "game_over"
    go_screen = app.root.get_screen.return_value
    assert go_screen.score == 5
    assert go_screen.distance == 12.5


def test_game_screen_fight_abandon_fails_run():
    """Abandoning a paused run fight ends the run at its current stats."""
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    app.root.current = "game"
    screen = game_flow.GameScreen()
    screen.fight_view = MagicMock()
    screen.game_view = MagicMock()
    screen.run = MagicMock()
    screen.run.score = 3
    screen.run.distance = 7.0
    screen.run.harvest = {}

    screen._on_fight_abandoned()

    assert app.root.current == "game_over"
    go_screen = app.root.get_screen.return_value
    assert go_screen.score == 3
    assert go_screen.distance == 7.0


def test_game_screen_fight_slot_used_clears_run_and_profile_slots():
    """A fight-consumed potion clears both the run loadout and profile slot."""
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    screen = game_flow.GameScreen()
    screen.run = MagicMock()

    screen._on_fight_slot_used(1, "potion_magnetism")

    screen.run.clear_loadout_slot.assert_called_once_with(1)
    app.profile_manager.use_run_slot.assert_called_once_with(1)


def test_game_screen_escape_during_fight_routes_to_fight_view():
    """Fight input, including Escape, goes to FightView instead of quit."""
    from quick_herbalist.screens import game_flow

    app = _setup_game_screen_app()
    screen = game_flow.GameScreen()
    screen.fight_view = MagicMock()
    screen.fight_view.on_keyboard_down.return_value = True
    screen.game_view = MagicMock()

    handled = screen._on_keyboard_down(None, (27, "escape"), "", ())

    assert handled is True
    screen.fight_view.on_keyboard_down.assert_called_once_with("escape")
    assert app.root.current == "game"


def test_fight_screen_enter_builds_fight_and_starts_view(monkeypatch):
    """Gym fight screen builds a spider fight and starts its view."""
    from quick_herbalist.run import SpriteGeometry
    from quick_herbalist.screens import fight_screen

    app = _setup_game_screen_app()
    app.selected_gym_enemy = "spider"
    geometry = SpriteGeometry(region_size=(128, 128), hitbox=(0, 0, 128, 128))
    app.sprite_manager.geometry.side_effect = lambda name: geometry
    monkeypatch.setattr(fight_screen, "FightView", MagicMock())
    monkeypatch.setattr(fight_screen, "FightAI", MagicMock())

    screen = FightScreen()
    screen.on_enter()

    assert screen.fight.enemy.size == (64, 64)
    assert screen.fight_view is fight_screen.FightView.return_value
    screen.fight_view.start.assert_called_once_with()
    assert screen.fight_view in screen.widgets


def test_fight_screen_enter_shows_and_marks_hint_on_first_fight(monkeypatch):
    """First gym fight requests the fight hint view and remembers it in profile."""
    from quick_herbalist.screens import fight_screen

    app = _setup_game_screen_app()
    app.selected_gym_enemy = "spider"
    app.profile_manager.should_show_fight_hint.return_value = True
    monkeypatch.setattr(fight_screen, "FightView", MagicMock())
    monkeypatch.setattr(fight_screen, "FightAI", MagicMock())

    screen = FightScreen()
    screen.on_enter()

    assert fight_screen.FightView.call_args.kwargs["show_hint"] is True
    app.profile_manager.mark_fight_hint_seen.assert_called_once_with()


def test_fight_screen_win_records_upgrade_and_shows_overlay(monkeypatch):
    """Gym win saves both stats and shows the localized result overlay."""
    from quick_herbalist.fight import FightOutcome
    from quick_herbalist.screens import fight_screen

    app = _setup_game_screen_app()
    app.profile_manager.record_fight_win.return_value = {"reach": 64, "power": 12}
    overlay_cls = MagicMock()
    overlay = overlay_cls.return_value
    monkeypatch.setattr(fight_screen, "FightResultOverlay", overlay_cls)
    screen = FightScreen()
    fight_view = MagicMock()
    screen.fight_view = fight_view

    screen._on_finished(FightOutcome.WON)

    app.profile_manager.record_fight_win.assert_called_once_with()
    fight_view.stop.assert_called_once_with()
    assert screen.fight_view is None
    args = overlay_cls.call_args.args
    assert args[0] == "Fight Won"
    assert args[1] == "Reach: 64    Power: 12"
    assert screen.result_overlay is overlay
    assert overlay in screen.widgets


def test_fight_screen_loss_does_not_record_upgrade(monkeypatch):
    """Gym loss shows the lost overlay without changing stats."""
    from quick_herbalist.fight import FightOutcome
    from quick_herbalist.screens import fight_screen

    app = _setup_game_screen_app()
    app.profile_manager.get_fight_stats.return_value = {"reach": 60, "power": 10}
    overlay_cls = MagicMock()
    monkeypatch.setattr(fight_screen, "FightResultOverlay", overlay_cls)
    screen = FightScreen()
    screen.fight_view = MagicMock()

    screen._on_finished(FightOutcome.LOST)

    app.profile_manager.record_fight_win.assert_not_called()
    assert overlay_cls.call_args.args[0] == "Fight Lost"
    assert overlay_cls.call_args.args[1] == "Reach: 60    Power: 10"


def test_fight_screen_abandon_returns_to_game_menu():
    """Abandoning a gym fight returns to the game menu hub."""
    _setup_game_screen_app()
    screen = FightScreen()
    screen.fight_view = MagicMock()

    screen._on_abandon()

    assert screen.manager.current == "game_menu"
    assert screen.fight_view is None


def test_fight_screen_slot_used_consumes_profile_potion():
    """Gym fight potion use consumes the profile run slot."""
    app = _setup_game_screen_app()
    screen = FightScreen()

    screen._on_slot_used(0, "potion_magnetism")

    app.profile_manager.use_run_slot.assert_called_once_with(0)


def test_fight_screen_keyboard_routes_to_fight_or_result():
    """Fight keys go to the view while active and to menu on result."""
    _setup_game_screen_app()
    screen = FightScreen()
    screen.fight_view = MagicMock()
    screen.fight_view.on_keyboard_down.return_value = True

    handled = screen._on_keyboard_down(None, (27, "escape"), "", ())

    assert handled is True
    screen.fight_view.on_keyboard_down.assert_called_once_with("escape")

    screen.fight_view = None
    screen.result_overlay = MagicMock()
    handled = screen._on_keyboard_down(None, (27, "escape"), "", ())

    assert handled is True
    assert screen.manager.current == "game_menu"


def test_game_won_sprite_keeps_frame_aspect_ratio():
    """Win-screen harvest icons must not be stretched by the row height."""
    app = _make_app(next_level=2)
    sprite = MagicMock()
    sprite.frames_data = [types.SimpleNamespace(w=64, h=64)]
    app.sprite_manager.get.return_value = sprite

    screen = GameWonScreen()
    screen.harvest = {"dandelion_sprite": 5}
    screen.on_pre_enter()

    assert kivy_boxlayout_module.BoxLayout.call_args.kwargs["height"] == 64
    assert sprite.size_hint == (None, None)
    assert sprite.size == (64, 64)


def _setup_greenhouse_app(inventory=None, greenhouse=None, known=None):
    """Build a fake running app wired for the greenhouse screen."""
    from quick_herbalist.greenhouse import FLOWER_SIZE  # noqa: F401

    app = _make_app()
    pm = app.profile_manager
    inventory = inventory if inventory is not None else {}
    greenhouse = greenhouse if greenhouse is not None else []
    pm.get_inventory.return_value = inventory
    pm.get_greenhouse.return_value = greenhouse
    if known is None:
        known = set(inventory) | {
            entry["sprite"]
            for entry in greenhouse
            if isinstance(entry, dict) and isinstance(entry.get("sprite"), str)
        }
    app.sprite_manager.names.return_value = known
    app.sprite_manager.get.side_effect = _make_sprite_mock
    return app


def _make_greenhouse_screen():
    """Build a greenhouse screen with greenhouse-local coordinates at the origin."""
    screen = GreenhouseScreen()
    screen.ids.greenhouse_area.x = 0
    screen.ids.greenhouse_area.y = 0
    return screen


def test_greenhouse_renders_inventory_chips_and_placed_flowers():
    """Inventory chips are draggable; placed flowers use animated sprites."""
    from quick_herbalist.core.config_parser import get_asset_path
    from quick_herbalist.greenhouse import FLOWER_SIZE

    kivy_uix_label_module.Label.reset_mock()
    app = _setup_greenhouse_app(
        inventory={"dandelion_sprite": 2},
        greenhouse=[{"sprite": "bluebell_sprite", "x": 100.0, "y": 150.0}],
    )

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()

    chips = [c.args[0] for c in screen.ids.inventory_strip.add_widget.call_args_list]
    assert len(chips) == 1
    assert chips[0].click_handler is None
    assert chips[0].drop_target is screen.ids.greenhouse_area
    assert chips[0].drag_proxy_size == FLOWER_SIZE
    assert chips[0].drag_image_source == get_asset_path("dandelion_sprite.png")
    texts = [c.kwargs.get("text") for c in kivy_uix_label_module.Label.call_args_list]
    assert "Dandelion (2x)" in texts
    assert app.sprite_manager.get.call_args_list == [
        call("dandelion_sprite"),
        call("bluebell_sprite"),
    ]
    assert screen.ids.greenhouse_area.add_widget.call_count == 1


def test_greenhouse_empty_inventory_shows_no_flowers_label():
    """An empty inventory shows the translated placeholder label."""
    kivy_uix_label_module.Label.reset_mock()
    _setup_greenhouse_app(inventory={})

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()

    added = [c.args[0] for c in screen.ids.inventory_strip.add_widget.call_args_list]
    assert added == [screen._empty_label]
    texts = [c.kwargs.get("text") for c in kivy_uix_label_module.Label.call_args_list]
    assert "No flowers" in texts


def test_greenhouse_inventory_drop_places_clamped_flower():
    """Dropping an inventory chip places the flower and consumes one unit."""
    _setup_greenhouse_app(inventory={"dandelion_sprite": 1})

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()
    chip = screen.ids.inventory_strip.add_widget.call_args_list[0].args[0]

    touch = MagicMock()
    touch.x = 1000
    touch.y = 1000
    chip.drop_handler(touch)

    placement = screen._placements[0]
    assert placement == {"sprite": "dandelion_sprite", "x": 588.0, "y": 418.0}
    assert screen._inventory == {}
    assert screen._dirty is True
    widget = screen._flower_widgets[id(placement)]
    assert widget.pos == (588 - 32, 418 - 32)
    assert widget.flower_sprite.pos == widget.pos
    assert widget.drop_target is screen.ids.greenhouse_area
    assert screen.ids.inventory_strip.add_widget.call_args_list[-1].args[0] is (screen._empty_label)


def test_greenhouse_inventory_drop_uses_greenhouse_local_coordinates():
    """Drop coordinates are converted from window space into greenhouse space."""
    _setup_greenhouse_app(inventory={"dandelion_sprite": 1})

    screen = _make_greenhouse_screen()
    screen.ids.greenhouse_area.x = 50
    screen.ids.greenhouse_area.y = 30
    screen.on_pre_enter()
    chip = screen.ids.inventory_strip.add_widget.call_args_list[0].args[0]

    touch = MagicMock()
    touch.x = 200
    touch.y = 130
    chip.drop_handler(touch)

    assert screen._placements == [{"sprite": "dandelion_sprite", "x": 150.0, "y": 100.0}]
    widget = screen._flower_widgets[id(screen._placements[0])]
    assert widget.pos == (50 + 150 - 32, 30 + 100 - 32)
    assert widget.flower_sprite.pos == widget.pos


def test_greenhouse_flower_widgets_follow_area_offset_when_it_moves():
    """Saved flower widgets re-align when the greenhouse rectangle position changes."""
    _setup_greenhouse_app(
        inventory={},
        greenhouse=[{"sprite": "bluebell_sprite", "x": 100.0, "y": 150.0}],
    )

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()
    screen.ids.greenhouse_area.x = 120
    screen.ids.greenhouse_area.y = 40
    screen._sync_flower_widget_positions()

    placement = screen._placements[0]
    widget = screen._flower_widgets[id(placement)]
    assert widget.pos == (120 + 100 - 32, 40 + 150 - 32)
    assert widget.flower_sprite.pos == widget.pos


def test_greenhouse_click_on_placed_flower_returns_it_to_inventory():
    """Clicking a placed flower removes it and restores the inventory count."""
    _setup_greenhouse_app(
        inventory={},
        greenhouse=[{"sprite": "bluebell_sprite", "x": 100.0, "y": 150.0}],
    )

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()
    placement = screen._placements[0]
    widget = screen._flower_widgets[id(placement)]

    widget.click_handler()

    assert screen._placements == []
    assert screen._inventory == {"bluebell_sprite": 1}
    assert screen._dirty is True
    screen.ids.greenhouse_area.remove_widget.assert_any_call(widget)
    added = [c.args[0] for c in screen.ids.inventory_strip.add_widget.call_args_list]
    assert added[-1] is screen._chips["bluebell_sprite"]["widget"]


def test_greenhouse_drop_outside_removes_placed_flower():
    """Dragging a placed flower outside the rectangle returns it to inventory."""
    _setup_greenhouse_app(
        inventory={},
        greenhouse=[{"sprite": "bluebell_sprite", "x": 100.0, "y": 150.0}],
    )

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()
    placement = screen._placements[0]
    widget = screen._flower_widgets[id(placement)]

    widget.drag_end_handler(MagicMock(), False)

    assert screen._placements == []
    assert screen._inventory == {"bluebell_sprite": 1}
    assert screen._dirty is True


def test_greenhouse_inner_drop_moves_flower_and_reorders_by_y():
    """Moving a flower updates its position and keeps lower Y flowers on top."""
    placements = [
        {"sprite": "dandelion_sprite", "x": 100.0, "y": 100.0},
        {"sprite": "bluebell_sprite", "x": 200.0, "y": 300.0},
    ]
    _setup_greenhouse_app(inventory={}, greenhouse=placements)

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()
    placements = screen._placements
    first_widget = screen._flower_widgets[id(placements[0])]
    second_widget = screen._flower_widgets[id(placements[1])]
    added_initial = [c.args[0] for c in screen.ids.greenhouse_area.add_widget.call_args_list]
    assert added_initial == [second_widget, first_widget]

    screen.ids.greenhouse_area.add_widget.reset_mock()
    touch = MagicMock()
    touch.x = 150
    touch.y = 400
    first_widget.drop_handler(touch)

    assert placements[0] == {"sprite": "dandelion_sprite", "x": 150.0, "y": 400.0}
    assert first_widget.pos == (150 - 32, 400 - 32)
    assert first_widget.flower_sprite.pos == first_widget.pos
    added_after = [c.args[0] for c in screen.ids.greenhouse_area.add_widget.call_args_list]
    assert added_after == [first_widget, second_widget]


def test_greenhouse_equal_y_keeps_saved_order():
    """Two flowers with equal Y draw in saved order, later saved on top."""
    placements = [
        {"sprite": "dandelion_sprite", "x": 100.0, "y": 200.0},
        {"sprite": "bluebell_sprite", "x": 200.0, "y": 200.0},
    ]
    _setup_greenhouse_app(inventory={}, greenhouse=placements)

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()

    placements = screen._placements
    added = [c.args[0] for c in screen.ids.greenhouse_area.add_widget.call_args_list]
    assert added == [
        screen._flower_widgets[id(placements[0])],
        screen._flower_widgets[id(placements[1])],
    ]


def test_greenhouse_saves_only_on_leave_when_changed():
    """State is committed once on leaving; unchanged state is not saved."""
    app = _setup_greenhouse_app(inventory={"dandelion_sprite": 1})

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()
    chip = screen.ids.inventory_strip.add_widget.call_args_list[0].args[0]
    touch = MagicMock()
    touch.x = 100
    touch.y = 100
    chip.drop_handler(touch)
    app.profile_manager.apply_greenhouse_state.assert_not_called()

    screen.on_leave()
    app.profile_manager.apply_greenhouse_state.assert_called_once_with({}, screen._placements)
    screen.on_leave()
    assert app.profile_manager.apply_greenhouse_state.call_count == 1


def test_greenhouse_leave_without_changes_skips_save():
    """Simply viewing the greenhouse does not rewrite the profile."""
    app = _setup_greenhouse_app(
        inventory={"dandelion_sprite": 1},
        greenhouse=[{"sprite": "bluebell_sprite", "x": 100.0, "y": 150.0}],
    )

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()
    screen.on_leave()

    app.profile_manager.apply_greenhouse_state.assert_not_called()


def test_greenhouse_drops_unknown_sprite_and_saves_on_leave():
    """Unknown stored greenhouse sprites are dropped with a warning and persisted."""
    app = _setup_greenhouse_app(
        inventory={},
        greenhouse=[{"sprite": "legacy_flower", "x": 100.0, "y": 150.0}],
        known=set(),
    )

    screen = _make_greenhouse_screen()
    screen.on_pre_enter()

    assert screen._placements == []
    assert screen._dirty is True
    screen.on_leave()
    app.profile_manager.apply_greenhouse_state.assert_called_once_with({}, [])


def test_draggable_hides_original_and_reports_outside_drop():
    """Draggable hides while moving and reports a drop outside the target."""
    from quick_herbalist.screens.widgets import Draggable

    widget = Draggable()
    widget.collide_point = lambda x, y: True
    widget.hide_on_drag = True
    widget.drag_image_source = "dandelion.png"
    widget.drag_proxy_size = 64
    widget.drop_target = MagicMock()
    widget.drop_target.collide_point.return_value = False
    widget.drop_handler = MagicMock()
    widget.click_handler = MagicMock()
    widget.drag_end_handler = MagicMock()
    root_window = MagicMock()
    widget.get_root_window = lambda: root_window
    touch = types.SimpleNamespace(x=10, y=10, sx=10, sy=10, pos=(10, 10), ud={})

    widget.on_touch_down(touch)
    touch.x = 100
    touch.y = 100
    touch.pos = (100, 100)
    widget.on_touch_move(touch)
    assert widget.opacity == 0
    widget.on_touch_up(touch)

    assert widget.opacity == 1
    root_window.remove_widget.assert_called_once()
    widget.drop_handler.assert_not_called()
    widget.click_handler.assert_not_called()
    widget.drag_end_handler.assert_called_once_with(touch, False)


def test_draggable_inside_drop_and_click_are_distinct():
    """A moved release inside the target drops; an unmoved release clicks."""
    from quick_herbalist.screens.widgets import Draggable

    widget = Draggable()
    widget.collide_point = lambda x, y: True
    widget.drop_target = MagicMock()
    widget.drop_target.collide_point.return_value = True
    widget.drop_handler = MagicMock()
    widget.click_handler = MagicMock()
    widget.drag_end_handler = MagicMock()
    widget.get_root_window = lambda: MagicMock()
    touch = types.SimpleNamespace(x=10, y=10, sx=10, sy=10, pos=(10, 10), ud={})

    widget.on_touch_down(touch)
    touch.x = 100
    touch.y = 100
    touch.pos = (100, 100)
    widget.on_touch_move(touch)
    widget.on_touch_up(touch)
    widget.drop_handler.assert_called_once_with(touch)
    widget.drag_end_handler.assert_called_once_with(touch, True)
    widget.click_handler.assert_not_called()

    widget.on_touch_down(touch)
    widget.on_touch_up(touch)
    widget.click_handler.assert_called_once_with()
