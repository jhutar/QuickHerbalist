"""In-run flow screens: game view host, level completed, game over."""

import logging
from functools import partial

from kivy.app import App
from kivy.clock import Clock
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label

from quick_herbalist.core.level_config import level_for
from quick_herbalist.fight import Fight, FightOutcome
from quick_herbalist.fight_ai import FightAI
from quick_herbalist.game.fight_view import FightView
from quick_herbalist.game.scene import GameView
from quick_herbalist.localization import _
from quick_herbalist.run import Outcome, Run, RunOutcome
from quick_herbalist.screens.base import KeyboardScreen, load_screen_kv

logger = logging.getLogger(__name__)

# Full cheer animation loops shown before switching to the win screen.
VICTORY_CHEER_LOOPS = 3


class GameScreen(KeyboardScreen):
    """Screen displaying the game view and owning profile and screen flow."""

    _win_switch_event = None
    fight_view = None

    def on_enter(self):
        """Build the run for this level, create the view, and start the loop."""
        super().on_enter()
        app = App.get_running_app()
        level_number = app.selected_level_number or app.profile_manager.next_level_number()
        level = level_for(app.levels, level_number)
        self.run = Run(
            level,
            recipes=app.recipes,
            loadout=app.profile_manager.get_run_loadout(),
            hints_enabled=app.profile_manager.hints_enabled(),
            seen_entities=app.profile_manager.get_seen_entities(),
            geometry=self._build_geometry(app.sprite_manager, level),
        )
        self._win_switch_event = None
        self.fight_view = None
        self.game_view = GameView(
            self.run,
            app.sprite_manager,
            on_events=self._on_run_events,
            character_name=app.profile_manager.active_character_name,
            level_number=level_number,
        )
        self.add_widget(self.game_view)
        self.game_view.start_game()

    def _build_geometry(self, sprite_manager, level):
        """Build the Sprite geometry lookup needed by the run."""
        names = {"hero_sprite"} | {entity.sprite for entity in level.entities}
        return {name: sprite_manager.geometry(name) for name in sorted(names)}

    def _on_run_events(self, events):
        """Apply profile effects and outcomes reported by the game view."""
        app = App.get_running_app()
        for hint in events.hints_triggered:
            app.profile_manager.mark_entity_seen(hint.entity_type)
        if events.slot_used is not None:
            slot_index, _potion_id = events.slot_used
            app.profile_manager.use_run_slot(slot_index)
        if events.outcome is not None:
            self._handle_outcome(events.outcome)
            return
        if events.fight_started is not None:
            self._start_fight(events.fight_started)

    def _start_fight(self, fight_due):
        """Pause the run and swap its view for a fight against the collided enemy."""
        app = App.get_running_app()
        self.game_view.pause_game()
        self.remove_widget(self.game_view)
        enemy_name = _("Spider") if fight_due.entity_type == "spider" else fight_due.entity_type
        fight = Fight(
            hero_geometry=app.sprite_manager.geometry("hero_sprite"),
            enemy_geometry=app.sprite_manager.geometry(fight_due.sprite_name),
            hero_stats=app.profile_manager.get_fight_stats(),
            loadout=self.run.loadout,
            ai=FightAI(),
        )
        show_hint = app.profile_manager.should_show_fight_hint()
        self.fight_view = FightView(
            fight,
            app.sprite_manager,
            enemy_sprite=fight_due.sprite_name,
            enemy_name=enemy_name,
            recipes=app.recipes,
            on_finished=self._on_fight_finished,
            on_slot_used=self._on_fight_slot_used,
            on_abandon=self._on_fight_abandoned,
            show_hint=show_hint,
        )
        self.add_widget(self.fight_view)
        if show_hint:
            app.profile_manager.mark_fight_hint_seen()
        self.fight_view.start()

    def _on_fight_finished(self, outcome):
        """Resume the run on a fight win, or fail the run on a fight loss."""
        app = App.get_running_app()
        self._remove_fight_view()
        if outcome == FightOutcome.WON:
            app.profile_manager.record_fight_win()
            self.add_widget(self.game_view)
            self.game_view.resume_game()
            return
        self._show_game_over(
            RunOutcome(
                result=Outcome.LOST,
                score=self.run.score,
                distance=self.run.distance,
                harvest=dict(self.run.harvest),
            )
        )

    def _on_fight_slot_used(self, slot_index, potion_id):
        """Consume a fight-used potion from both the run and the profile loadout."""
        self.run.clear_loadout_slot(slot_index)
        App.get_running_app().profile_manager.use_run_slot(slot_index)

    def _on_fight_abandoned(self):
        """Fail the run after the player abandons a pause during a run fight."""
        self._remove_fight_view()
        self._show_game_over(
            RunOutcome(
                result=Outcome.LOST,
                score=self.run.score,
                distance=self.run.distance,
                harvest=dict(self.run.harvest),
            )
        )

    def _remove_fight_view(self):
        """Stop and detach the fight view when present."""
        if self.fight_view is None:
            return
        self.fight_view.stop()
        self.remove_widget(self.fight_view)
        self.fight_view = None

    def _handle_outcome(self, outcome):
        """Save a win or switch immediately to game over on a loss."""
        if outcome.result == Outcome.LOST:
            self._show_game_over(outcome)
            return
        app = App.get_running_app()
        try:
            app.profile_manager.complete_level()
            for sprite, count in outcome.harvest.items():
                app.profile_manager.add_flowers(sprite, count)
        except Exception as e:
            logger.error("Failed to save profile on win: %s", e)
        self.game_view.play_cheer()
        delay = app.sprite_manager.duration("cheer_sprite") * VICTORY_CHEER_LOOPS
        self._win_switch_event = Clock.schedule_once(partial(self._show_won_screen, outcome), delay)

    def _show_game_over(self, outcome):
        """Switch immediately to the game over screen with run stats."""
        app = App.get_running_app()
        go_screen = app.root.get_screen("game_over")
        go_screen.score = outcome.score
        go_screen.distance = outcome.distance
        app.root.current = "game_over"

    def _show_won_screen(self, outcome, dt):
        """Switch to the win screen after the cheer; no-op if the run was left."""
        self._win_switch_event = None
        app = App.get_running_app()
        if app.root.current != "game":
            return
        won_screen = app.root.get_screen("game_won")
        won_screen.score = outcome.score
        won_screen.harvest = dict(outcome.harvest)
        app.root.current = "game_won"

    def on_leave(self):
        """Cancel pending win switch, stop the run, and remove the game view."""
        event = getattr(self, "_win_switch_event", None)
        if event is not None:
            Clock.unschedule(event)
            self._win_switch_event = None
        self._remove_fight_view()
        self.game_view.stop_game()
        self.remove_widget(self.game_view)
        super().on_leave()

    def _on_keyboard_down(self, keyboard, keycode, text, modifiers):
        """Handle keyboard shortcuts for the game screen."""
        key = keycode[1]
        if getattr(self, "fight_view", None) is not None:
            return self.fight_view.on_keyboard_down(key)
        # An open hint box owns the keyboard: its close keys must win over
        # the quit shortcut below, so route to the game view first.
        if self.game_view.hint_active:
            return self.game_view.on_keyboard_down(key)
        if key in ("escape", "q"):
            self.manager.current = "quit"
            return True
        return self.game_view.on_keyboard_down(key)

    def _on_keyboard_up(self, keyboard, keycode):
        """Handle keyboard key up events."""
        key = keycode[1]
        if getattr(self, "fight_view", None) is not None:
            return self.fight_view.on_keyboard_up(key)
        return self.game_view.on_keyboard_up(key)


class GameWonScreen(KeyboardScreen):
    """Screen shown when level is completed."""

    score = 0
    harvest = {}

    def on_pre_enter(self):
        """Initialize level completion UI."""
        self.ids.title.text = _("LEVEL COMPLETED!")
        self._render_harvest()
        self.ids.restart_btn.text = _("Next Level")
        self.ids.menu_btn.text = _("Game Menu")

    def _render_harvest(self):
        """Render one icon + name + count row per flower type collected this run."""
        app = App.get_running_app()
        box = self.ids.harvest_box
        box.clear_widgets()
        for sprite_name, count in self.harvest.items():
            row = BoxLayout(size_hint_y=None, height=64, spacing=10)
            sprite = app.sprite_manager.get(sprite_name)
            sprite.size_hint = (None, None)
            frame = sprite.frames_data[0]
            sprite.size = (64 * frame.w / frame.h, 64)
            row.add_widget(sprite)
            row.add_widget(
                Label(text=f"{_(sprite_name)}: {count}", font_size=28, color=(1, 1, 1, 1))
            )
            box.add_widget(row)

    def restart_game(self):
        """Start the level after the one just played, clamped at the last level."""
        app = App.get_running_app()
        app.selected_level_number = min(app.selected_level_number + 1, len(app.levels))
        self.manager.current = "game"

    def goto_menu(self):
        """Go to the game menu hub."""
        self.manager.current = "game_menu"


class GameOverScreen(KeyboardScreen):
    """Screen shown when player hits a stone."""

    score = 0
    distance = 0

    def on_pre_enter(self):
        """Initialize game over UI."""
        self.ids.title.text = _("GAME OVER!")
        self.ids.score_lbl.text = _("Collected: ") + str(self.score)
        self.ids.distance_lbl.text = _("Distance: ") + str(int(self.distance))
        self.ids.restart_btn.text = _("Play Again")
        self.ids.menu_btn.text = _("Game Menu")

    def on_back(self):
        """Quit the app from the game over screen."""
        App.get_running_app().stop()

    def restart_game(self):
        """Restart game."""
        self.manager.current = "game"

    def goto_menu(self):
        """Go to the game menu hub."""
        self.manager.current = "game_menu"


load_screen_kv("game_won.kv")
load_screen_kv("game_over.kv")
