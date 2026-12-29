"""Game scene adapter: renders a Run in Kivy, maps input, forwards events."""

import math

from kivy.clock import Clock
from kivy.uix.widget import Widget

from quick_herbalist.game.hints import HintBox, hint_text
from quick_herbalist.game.hud import GameHud
from quick_herbalist.game.widgets import Background, Player
from quick_herbalist.localization import _

# Keys that dismiss an open hint box (Kivy key names, see kivy.core.window
# keycodes: Esc is 'escape', Space is 'spacebar').
HINT_CLOSE_KEYS = ("escape", "enter", "spacebar")


class GameView(Widget):
    """Kivy adapter for one Run: widget sync, input mapping, visual events."""

    def __init__(
        self,
        run,
        sprite_manager,
        on_events=None,
        character_name=None,
        level_number=1,
        **kwargs,
    ):
        """Create the scene widgets for run and start with active input."""
        super().__init__(**kwargs)
        self.active = True
        self.run = run
        self.sprite_manager = sprite_manager
        self._on_events = on_events
        self.character_name = character_name
        self.level_number = level_number
        self._entity_widgets = {}
        self._hint_box = None

        self.background = Background(self.sprite_manager, run.level.background)
        self.add_widget(self.background)

        self.hero = Player(self.sprite_manager)
        self.add_widget(self.hero)
        self._sync_hero()

        self.hud = GameHud()
        self.add_widget(self.hud)
        self._update_hud()

    @property
    def hint_active(self):
        """True while a tutorial hint box pauses the run."""
        return self.run.hint_active

    def start_game(self):
        """Start the 60 Hz update loop."""
        self.active = True
        Clock.schedule_interval(self.update, 1.0 / 60)

    def pause_game(self):
        """Pause the update loop while keeping run and widget state intact."""
        self.active = False
        Clock.unschedule(self.update)

    def resume_game(self):
        """Resume the update loop after a paused fight."""
        self.active = True
        Clock.schedule_interval(self.update, 1.0 / 60)

    def stop_game(self):
        """Stop the update loop, cancel collect swap, and clear hints."""
        self.active = False
        self.hero.cancel_collect()
        self._remove_hint_box()
        self.run.close_hints()
        Clock.unschedule(self.update)

    def play_cheer(self):
        """Swap the hero visual to the victory cheer animation."""
        self.hero.play_cheer()

    def update(self, dt):
        """Advance the run one step, sync widgets, and forward events."""
        if not self.active or self.run.hint_active or self.run.finished:
            return
        events = self.run.step(dt)
        self._play_events(events)
        self._sync_widgets()
        self._sync_hero()
        if self.run.outcome is not None:
            self.stop_game()
            self._notify(events)
            return
        self.background.update(self.run.game_speed * dt * 60)
        self._update_hud()
        self._notify(events)

    def _play_events(self, events):
        """Play one-shot visuals for collected entities and newly shown hints."""
        for _sprite_name in events.collected:
            self.hero.play_collect()
        if events.hint_shown is not None:
            self._open_hint_box(events.hint_shown)

    def _notify(self, events):
        """Forward run events to the screen-flow handler when one is attached."""
        if self._on_events is not None:
            self._on_events(events)

    def _sync_widgets(self):
        """Create, move, and remove Sprite widgets to mirror run entities."""
        live_ids = set()
        for entity in self.run.entities:
            live_ids.add(entity.id)
            widget = self._entity_widgets.get(entity.id)
            if widget is None:
                widget = self._create_entity_widget(entity)
                self._entity_widgets[entity.id] = widget
            widget.pos = entity.pos
            widget.size = entity.size
        for entity_id, widget in list(self._entity_widgets.items()):
            if entity_id not in live_ids:
                self.remove_widget(widget)
                del self._entity_widgets[entity_id]

    def _create_entity_widget(self, entity):
        """Create and add one Sprite widget, behind the hero when flagged."""
        widget = self.sprite_manager.get(entity.sprite_name)
        widget.pos = entity.pos
        widget.size = entity.size
        if entity.BEHIND_HERO:
            index = self.children.index(self.hero) + 1
            self.add_widget(widget, index=index)
        else:
            self.add_widget(widget)
        return widget

    def _sync_hero(self):
        """Mirror the run hero position onto the Player widget."""
        self.hero.pos = self.run.hero.pos

    def _open_hint_box(self, hint):
        """Show the HintBox for one due hint, replacing any open box."""
        self._remove_hint_box()
        title, description = hint_text(hint.entity_type)
        box = HintBox(
            self.sprite_manager,
            hint.sprite_name,
            title,
            description,
            on_close=self._dismiss_hint,
        )
        self.add_widget(box)
        self._hint_box = box

    def _remove_hint_box(self):
        """Remove the open hint box widget when present."""
        if self._hint_box is None:
            return
        self.remove_widget(self._hint_box)
        self._hint_box = None

    def _dismiss_hint(self):
        """Dismiss the active hint and show the next queued one when present."""
        events = self.run.dismiss_hint()
        self._remove_hint_box()
        if events.hint_shown is not None:
            self._open_hint_box(events.hint_shown)

    def _update_hud(self):
        """Refresh all HUD labels from the current run state."""
        self.hud.set_character(self.character_name, self.level_number)
        self.hud.set_score(self.run.score)
        self.hud.set_distance(self.run.distance)
        self.hud.set_effects(self._effect_lines())

    def _effect_lines(self):
        """Build HUD effect lines: each active effect with whole seconds left."""
        lines = []
        for effect in self.run.active_effects:
            recipe = self.run.recipe_for(effect.potion_id)
            name = _(recipe.name_key) if recipe else effect.potion_id
            lines.append(f"{name} {math.ceil(effect.remaining)}")
        return lines

    def on_touch_down(self, touch):
        """Propagate touch to children first; start movement if unconsumed.

        Calling super() is required: without it this override starves the whole
        child subtree (hud, HintBox, ...) of all touches, because Kivy's child
        dispatch loop lives in the default Widget.on_touch_down.
        """
        if super().on_touch_down(touch):
            return True
        self.run.start_touch(touch.y)
        return True

    def on_touch_move(self, touch):
        """Forward touch movement to the run's touch target."""
        self.run.move_touch(touch.y)
        return True

    def on_touch_up(self, touch):
        """End touch-based movement."""
        self.run.end_touch()
        return True

    def on_keyboard_down(self, key):
        """Map key down to hint dismiss, potion slots, or movement."""
        if self.run.hint_active:
            if key in HINT_CLOSE_KEYS:
                self._dismiss_hint()
            return True  # all game input is dead while a hint is on screen
        if key in ("1", "2", "3"):
            events = self.run.use_slot(int(key) - 1)
            self._update_hud()
            self._notify(events)
            return True
        if key in ("up", "w"):
            self.run.set_move("up", True)
            return True
        if key in ("down", "s"):
            self.run.set_move("down", True)
            return True
        return False

    def on_keyboard_up(self, key):
        """Map key up to stopping movement."""
        if key in ("up", "w"):
            self.run.set_move("up", False)
            return True
        if key in ("down", "s"):
            self.run.set_move("down", False)
            return True
        return False
