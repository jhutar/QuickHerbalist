"""Gym fight screen: hosts a FightView and a localized result overlay."""

from kivy.app import App

from quick_herbalist.fight import Fight, FightOutcome
from quick_herbalist.fight_ai import FightAI
from quick_herbalist.game.fight_hud import FightResultOverlay
from quick_herbalist.game.fight_view import FightView
from quick_herbalist.localization import _
from quick_herbalist.screens.base import KeyboardScreen
from quick_herbalist.screens.gym import GYM_ENEMY_SPRITES


class FightScreen(KeyboardScreen):
    """Screen for a gym fight and its win/loss result overlay."""

    fight_view = None
    result_overlay = None

    def on_enter(self):
        """Build the fight for the selected enemy and start its loop."""
        super().on_enter()
        app = App.get_running_app()
        enemy_id = getattr(app, "selected_gym_enemy", "spider")
        enemy_sprite = GYM_ENEMY_SPRITES.get(enemy_id, "spider_sprite")
        enemy_name = _("Spider") if enemy_id == "spider" else enemy_id
        self.fight = Fight(
            hero_geometry=app.sprite_manager.geometry("hero_sprite"),
            enemy_geometry=app.sprite_manager.geometry(enemy_sprite),
            hero_stats=app.profile_manager.get_fight_stats(),
            loadout=app.profile_manager.get_run_loadout(),
            ai=FightAI(),
        )
        show_hint = app.profile_manager.should_show_fight_hint()
        self.fight_view = FightView(
            self.fight,
            app.sprite_manager,
            enemy_sprite=enemy_sprite,
            enemy_name=enemy_name,
            recipes=app.recipes,
            on_finished=self._on_finished,
            on_slot_used=self._on_slot_used,
            on_abandon=self._on_abandon,
            show_hint=show_hint,
        )
        self.add_widget(self.fight_view)
        if show_hint:
            app.profile_manager.mark_fight_hint_seen()
        self.fight_view.start()

    def _on_finished(self, outcome):
        """Show the result overlay and persist an upgrade on a win."""
        app = App.get_running_app()
        if outcome == FightOutcome.WON:
            stats = app.profile_manager.record_fight_win()
            title = _("Fight Won")
        else:
            stats = app.profile_manager.get_fight_stats()
            title = _("Fight Lost")
        detail = f"{_('Reach: ')}{stats['reach']}    {_('Power: ')}{stats['power']}"
        self._remove_fight_view()
        self.result_overlay = FightResultOverlay(title, detail, self._back_to_menu)
        self.add_widget(self.result_overlay)

    def _on_slot_used(self, slot_index, potion_id):
        """Consume a used fight potion from the profile loadout."""
        App.get_running_app().profile_manager.use_run_slot(slot_index)

    def _on_abandon(self):
        """Leave the gym fight for the game menu after an abandoned pause."""
        self._remove_fight_view()
        self.manager.current = "game_menu"

    def _remove_fight_view(self):
        """Stop and detach the fight view when present."""
        if self.fight_view is None:
            return
        self.fight_view.stop()
        self.remove_widget(self.fight_view)
        self.fight_view = None

    def _back_to_menu(self):
        """Return to the game menu hub from the result overlay."""
        self.manager.current = "game_menu"

    def on_back(self):
        """Return to the game menu hub."""
        self.manager.current = "game_menu"

    def on_leave(self):
        """Stop the fight and detach any result overlay before leaving."""
        self._remove_fight_view()
        if self.result_overlay is not None:
            self.remove_widget(self.result_overlay)
            self.result_overlay = None
        super().on_leave()

    def _on_keyboard_down(self, keyboard, keycode, text, modifiers):
        """Route fight keys to the view, or result keys to the game menu."""
        key = keycode[1]
        if self.fight_view is not None:
            return self.fight_view.on_keyboard_down(key)
        if self.result_overlay is not None and key in ("escape", "enter", "spacebar", "q"):
            self._back_to_menu()
            return True
        return False

    def _on_keyboard_up(self, keyboard, keycode):
        """Forward key-up events to the active fight view."""
        if self.fight_view is not None:
            return self.fight_view.on_keyboard_up(keycode[1])
        return False
