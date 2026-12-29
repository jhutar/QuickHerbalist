"""Application entry: window config, App class, and main()."""

import logging

# Kivy setup (force window size before other imports)
from kivy.config import Config

Config.set("graphics", "width", "800")
Config.set("graphics", "height", "600")
Config.set("graphics", "resizable", "0")

from kivy.app import App  # noqa: E402
from kivy.uix.screenmanager import FadeTransition, ScreenManager  # noqa: E402

from quick_herbalist import debug  # noqa: E402
from quick_herbalist.cli import parse_args  # noqa: E402
from quick_herbalist.core.config_parser import get_asset_path  # noqa: E402
from quick_herbalist.core.level_config import LevelConfigError, load_levels  # noqa: E402
from quick_herbalist.core.sprite_manager import SpriteManager  # noqa: E402
from quick_herbalist.localization import initialize_locale, select_locale  # noqa: E402
from quick_herbalist.potions import RecipeError, load_recipes  # noqa: E402
from quick_herbalist.profile_store import YamlProfileStore  # noqa: E402
from quick_herbalist.profiles import ProfileManager  # noqa: E402
from quick_herbalist.screens import (  # noqa: E402
    FightScreen,
    GameMenuScreen,
    GameOverScreen,
    GameScreen,
    GameWonScreen,
    GreenhouseScreen,
    GymScreen,
    LoadCharacterScreen,
    MenuScreen,
    NewCharacterScreen,
    PotionsScreen,
    QuitScreen,
)


class QuickHerbalistApp(App):
    """Main application for Quick Herbalist game."""

    def __init__(self, profile_store=None, **kwargs):
        """Create the app with an optional injected profile store."""
        super().__init__(**kwargs)
        self._profile_store = profile_store

    def build(self):
        """Build the app with screen manager and all screens."""
        logger = logging.getLogger(__name__)
        store = (
            self._profile_store
            if self._profile_store is not None
            else YamlProfileStore(self.user_data_dir)
        )
        self.profile_manager = ProfileManager(store)
        try:
            self.locale = select_locale(self.profile_manager.settings.get("locale"))
        except ValueError as e:
            logger.error("Refusing to start, invalid locale configuration: %s", e)
            raise SystemExit(str(e)) from e
        initialize_locale(self.locale)
        self.sprite_manager = SpriteManager()
        # Level chosen on the game menu; None means the next available level.
        self.selected_level_number = None
        # Enemy chosen on the gym screen.
        self.selected_gym_enemy = "spider"
        try:
            self.levels = load_levels(get_asset_path("levels.yaml"), self.sprite_manager.names())
        except LevelConfigError as e:
            logger.error("Refusing to start, invalid level definitions:\n%s", e)
            raise SystemExit(str(e)) from e
        try:
            self.recipes = load_recipes(get_asset_path("recipes.yaml"), self.sprite_manager.names())
        except RecipeError as e:
            logger.error("Refusing to start, invalid recipe definitions:\n%s", e)
            raise SystemExit(str(e)) from e

        sm = ScreenManager()
        # Fade between screens: the default slide would show the whole game
        # world moving sideways at the exact moment the run stops, feeding the
        # motion aftereffect of the long uniform scroll.
        sm.transition = FadeTransition()
        sm.add_widget(MenuScreen(name="menu"))
        sm.add_widget(NewCharacterScreen(name="new_character"))
        sm.add_widget(LoadCharacterScreen(name="load_character"))
        sm.add_widget(PotionsScreen(name="potions"))
        sm.add_widget(GreenhouseScreen(name="greenhouse"))
        sm.add_widget(GymScreen(name="gym"))
        sm.add_widget(GameMenuScreen(name="game_menu"))
        sm.add_widget(GameScreen(name="game"))
        sm.add_widget(FightScreen(name="fight"))
        sm.add_widget(GameWonScreen(name="game_won"))
        sm.add_widget(QuitScreen(name="quit"))
        sm.add_widget(GameOverScreen(name="game_over"))

        # Skip main menu and redirect directly to "new_character" if no active character exists
        if self.profile_manager.active_character_name is None:
            sm.current = "new_character"
        else:
            sm.current = "menu"

        return sm


def main(argv=None):
    """Entry point: parse options, configure debug mode, and run the app."""
    args = parse_args(argv)
    debug.enabled = args.debug
    QuickHerbalistApp().run()


if __name__ == "__main__":
    main()
