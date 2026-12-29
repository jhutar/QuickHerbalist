"""Gym preparation screen: pick an enemy and start a practice fight."""

from kivy.app import App

from quick_herbalist.localization import _
from quick_herbalist.screens.base import KeyboardScreen, load_screen_kv
from quick_herbalist.screens.widgets import OptionMenu  # noqa: F401  (Factory registration)

# Enemy id -> run/fight sprite name; only spider is available for now.
GYM_ENEMY_SPRITES = {"spider": "spider_sprite"}


class GymScreen(KeyboardScreen):
    """Screen for choosing a gym enemy before the fight starts."""

    def on_pre_enter(self):
        """Initialize labels, enemy picker options, and buttons."""
        app = App.get_running_app()
        self.ids.title.text = _("Gym")
        self.ids.enemy_lbl.text = _("Enemy")
        self._enemy_labels = {"spider": _("Spider")}
        labels = [self._enemy_labels[enemy_id] for enemy_id in GYM_ENEMY_SPRITES]
        self.ids.enemy_options.options = labels
        selected = getattr(app, "selected_gym_enemy", "spider")
        self.ids.enemy_options.value = self._enemy_labels.get(selected, labels[0])
        self.ids.start_btn.text = _("Start Fight")
        self.ids.back_btn.text = _("Back to Game Menu")

    def start_fight(self):
        """Store the chosen enemy and open the gym fight screen."""
        app = App.get_running_app()
        chosen_label = self.ids.enemy_options.value
        chosen = "spider"
        for enemy_id, label in self._enemy_labels.items():
            if label == chosen_label:
                chosen = enemy_id
                break
        app.selected_gym_enemy = chosen
        self.manager.current = "fight"

    def on_back(self):
        """Return to the game menu hub."""
        self.manager.current = "game_menu"


load_screen_kv("gym.kv")
