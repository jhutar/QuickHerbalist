"""Fight scene adapter: renders a Fight in Kivy, maps input, and drives the loop."""

import math

from kivy.clock import Clock
from kivy.uix.image import Image
from kivy.uix.widget import Widget

from quick_herbalist.core.config_parser import get_asset_path
from quick_herbalist.fight import FightOutcome
from quick_herbalist.game.fight_hud import FightHud, FightPauseOverlay
from quick_herbalist.game.fight_touch import FightTouchControls
from quick_herbalist.game.hints import HINT_CLOSE_KEYS, HintBox, fight_hint_text
from quick_herbalist.localization import _
from quick_herbalist.run import SCREEN_H, SCREEN_W

BG_W = 885
BG_H = 664
PAN_X = BG_W - SCREEN_W
PAN_Y = BG_H - SCREEN_H
SHAKE_DURATION = 0.2
SHAKE_AMPLITUDE = 8.0
BLOCK_KEYS = ("lshift", "left shift", "shift")
MOVE_KEYS = {
    "up": ("up", "w"),
    "down": ("down", "s"),
    "left": ("left", "a"),
    "right": ("right", "d"),
}


class FightView(Widget):
    """Kivy adapter for one Fight: world rendering, HUD, input, and pause."""

    def __init__(
        self,
        fight,
        sprite_manager,
        enemy_sprite="spider_sprite",
        enemy_name=None,
        recipes=None,
        on_finished=None,
        on_slot_used=None,
        on_abandon=None,
        show_hint=False,
        **kwargs,
    ):
        """Create the fight scene widgets and start with input ready."""
        super().__init__(**kwargs)
        self.size = (SCREEN_W, SCREEN_H)
        self.pos = (0, 0)
        self.fight = fight
        self.sprite_manager = sprite_manager
        self.enemy_sprite = enemy_sprite
        self.enemy_name = enemy_name if enemy_name is not None else _("Spider")
        self.recipes = list(recipes or [])
        self._on_finished = on_finished
        self._on_slot_used = on_slot_used
        self._on_abandon = on_abandon
        self.active = False
        self.paused = False
        self.pause_overlay = None
        self._hint_box = None
        self._shake_time = 0.0
        self._finished_notified = False
        self._enemy_prefix = self._prefix_for(enemy_sprite)
        self.world = self._build_world()
        self.add_widget(self.world)
        self.hud = FightHud()
        self.add_widget(self.hud)
        self.touch = FightTouchControls(self.fight, self._use_slot, self.pause)
        self.add_widget(self.touch)
        if show_hint:
            self._open_hint_box()
        self._sync_visuals()
        self._sync_animation()
        self._update_hud()

    @staticmethod
    def _prefix_for(sprite_name):
        """Return the sprite key prefix (e.g. 'spider') for one enemy sprite name."""
        suffix = "_sprite"
        return sprite_name[: -len(suffix)] if sprite_name.endswith(suffix) else sprite_name

    def _build_world(self):
        """Create the clipped-able world layer with background, fighters, foreground."""
        world = Widget(size=(SCREEN_W, SCREEN_H), pos=(0, 0))
        self.background = self._make_image("fight-background.png")
        world.add_widget(self.background)
        hero = self.sprite_manager.get("hero_sprite")
        hero.size = self.fight.hero.size
        world.add_widget(hero)
        enemy = self.sprite_manager.get(self.enemy_sprite)
        enemy.size = self.fight.enemy.size
        world.add_widget(enemy)
        self._sprites = {"hero": hero, "enemy": enemy}
        self._sprite_keys = {"hero": "hero_sprite", "enemy": self.enemy_sprite}
        self.foreground = self._make_image("fight-foreground.png")
        world.add_widget(self.foreground)
        return world

    @staticmethod
    def _make_image(filename):
        """Create a 1:1 unscaled image widget for the given asset file."""
        image = Image(
            source=get_asset_path(filename),
            allow_stretch=False,
            keep_ratio=False,
            size_hint=(None, None),
            size=(BG_W, BG_H),
        )
        return image

    @property
    def hint_active(self):
        """True while the first-time fight hint pauses the fight."""
        return self._hint_box is not None

    def start(self):
        """Start the 60 Hz fight loop."""
        self.active = True
        Clock.schedule_interval(self.update, 1.0 / 60)

    def stop(self):
        """Stop the fight loop and remove any open hint box."""
        self.active = False
        self._remove_hint_box()
        Clock.unschedule(self.update)

    def update(self, dt):
        """Advance the fight one step, sync visuals, and notify on finish."""
        if not self.active or self.paused or self._hint_box is not None:
            return
        events = self.fight.step(dt)
        if events.hit_landed:
            self._shake_time = SHAKE_DURATION
        self._tick_shake(dt)
        self._sync_visuals()
        self._sync_animation()
        self._update_hud()
        if self.fight.finished:
            self._finish()

    def _finish(self):
        """Stop the loop and hand the outcome to the screen exactly once."""
        if self._finished_notified:
            return
        self._finished_notified = True
        self.stop()
        if self._on_finished is not None:
            self._on_finished(self.fight.outcome)

    def _tick_shake(self, dt):
        """Decay the hit-shake timer."""
        if self._shake_time > 0:
            self._shake_time = max(0.0, self._shake_time - dt)

    def _shake_offset(self):
        """Return the current decaying (x, y) shake offset."""
        if self._shake_time <= 0:
            return (0.0, 0.0)
        amplitude = SHAKE_AMPLITUDE * (self._shake_time / SHAKE_DURATION)
        return (
            amplitude * math.sin(self._shake_time * 90.0),
            amplitude * 0.5 * math.cos(self._shake_time * 70.0),
        )

    def _sync_visuals(self):
        """Apply parallax, shake, and fighter positions to all scene widgets."""
        shake_x, shake_y = self._shake_offset()
        hero_center = self.fight.hero.center
        ratio_x = max(0.0, min(1.0, hero_center[0] / SCREEN_W))
        ratio_y = max(0.0, min(1.0, hero_center[1] / SCREEN_H))
        base_x = ratio_x * PAN_X - PAN_X + shake_x
        base_y = ratio_y * PAN_Y - PAN_Y + shake_y
        self.background.pos = (base_x, base_y)
        self.foreground.pos = (base_x, base_y)
        self._sprites["hero"].pos = (
            self.fight.hero.x + shake_x,
            self.fight.hero.y + shake_y,
        )
        self._sprites["enemy"].pos = (
            self.fight.enemy.x + shake_x,
            self.fight.enemy.y + shake_y,
        )

    def _sync_animation(self):
        """Swap fighter sprite widgets when their action state changes."""
        hero_key = self._fighter_key(self.fight.hero, "hero")
        if self.fight.outcome == FightOutcome.WON:
            hero_key = "cheer_sprite"
        enemy_key = self._fighter_key(self.fight.enemy, self._enemy_prefix)
        self._set_fighter_sprite("hero", hero_key)
        self._set_fighter_sprite("enemy", enemy_key)

    @staticmethod
    def _fighter_key(fighter, prefix):
        """Return the sprite name matching a fighter's block/strike/idle state."""
        if fighter.blocking:
            return f"{prefix}_block_sprite"
        if fighter.striking:
            return f"{prefix}_strike_sprite"
        return f"{prefix}_sprite"

    def _set_fighter_sprite(self, side, new_key):
        """Replace one fighter's sprite widget, keeping its world draw index."""
        if self._sprite_keys[side] == new_key:
            return
        fighter = self.fight.hero if side == "hero" else self.fight.enemy
        old = self._sprites[side]
        try:
            index = self.world.children.index(old)
        except ValueError:
            index = len(self.world.children)
        self.world.remove_widget(old)
        new_sprite = self.sprite_manager.get(new_key)
        new_sprite.size = fighter.size
        new_sprite.pos = old.pos
        self.world.add_widget(new_sprite, index=index)
        self._sprites[side] = new_sprite
        self._sprite_keys[side] = new_key

    def _update_hud(self):
        """Refresh HUD status bars and potion slot names."""
        slot_names = [
            self._potion_name(potion_id) if potion_id else "-"
            for potion_id in self.fight.hero_loadout
        ]
        slot_text = "   ".join(f"{index + 1}: {name}" for index, name in enumerate(slot_names))
        self.hud.update(self.fight, self.enemy_name, slot_text)

    def _potion_name(self, potion_id):
        """Return a localized potion display name, or the id when no recipe exists."""
        recipe = next((item for item in self.recipes if item.id == potion_id), None)
        return _(recipe.name_key) if recipe is not None else potion_id

    def _use_slot(self, slot_index):
        """Use a potion slot and forward consumed slots to the screen callback."""
        result = self.fight.use_slot(slot_index)
        if result is not None and self._on_slot_used is not None:
            self._on_slot_used(*result)
        self._update_hud()
        return result

    def _open_hint_box(self):
        """Show the centered first-time fight hint over the fight scene."""
        title, description = fight_hint_text()
        self._hint_box = HintBox(
            self.sprite_manager,
            "hero_sprite",
            title,
            description,
            on_close=self._dismiss_hint,
        )
        self.add_widget(self._hint_box)

    def _remove_hint_box(self):
        """Detach the fight hint box widget when present."""
        if self._hint_box is None:
            return
        self.remove_widget(self._hint_box)
        self._hint_box = None

    def _dismiss_hint(self):
        """Close the first-time fight hint and let the fight continue."""
        self._remove_hint_box()

    def pause(self):
        """Show the pause overlay and clear held inputs."""
        if self.paused or self._hint_box is not None or self.fight.finished or not self.active:
            return
        self.paused = True
        self._clear_inputs()
        self.pause_overlay = FightPauseOverlay(self.resume, self._abandon)
        self.add_widget(self.pause_overlay)

    def resume(self):
        """Hide the pause overlay and continue the fight."""
        if not self.paused:
            return
        self.paused = False
        if self.pause_overlay is not None:
            self.remove_widget(self.pause_overlay)
            self.pause_overlay = None

    def _abandon(self):
        """Stop the fight and notify the screen that it was abandoned."""
        self.stop()
        if self._on_abandon is not None:
            self._on_abandon()

    def _clear_inputs(self):
        """Release all hero movement and block inputs."""
        for direction in self._hero_move_directions():
            self.fight.set_move(direction, False)
        self.fight.set_block(False)

    @staticmethod
    def _hero_move_directions():
        """Return the four movement direction names accepted by Fight."""
        return ("up", "down", "left", "right")

    def on_keyboard_down(self, key):
        """Map key down to hint dismiss, pause, movement, strike, block, or slots."""
        if self._hint_box is not None:
            if key in HINT_CLOSE_KEYS:
                self._dismiss_hint()
            return True
        if self.fight.finished:
            return False
        if self.paused:
            if key in ("escape", "p"):
                self.resume()
            return True
        if key == "escape":
            self.pause()
            return True
        for direction, keys in MOVE_KEYS.items():
            if key in keys:
                self.fight.set_move(direction, True)
                return True
        if key == "spacebar":
            self.fight.request_strike()
            return True
        if key in BLOCK_KEYS:
            self.fight.set_block(True)
            return True
        if key in ("1", "2", "3"):
            self._use_slot(int(key) - 1)
            return True
        return False

    def on_keyboard_up(self, key):
        """Map key up to stopping movement or block."""
        if self._hint_box is not None:
            return True
        for direction, keys in MOVE_KEYS.items():
            if key in keys:
                self.fight.set_move(direction, False)
                return True
        if key in BLOCK_KEYS:
            self.fight.set_block(False)
            return True
        return False
