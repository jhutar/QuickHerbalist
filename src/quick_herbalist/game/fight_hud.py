"""Fight HUD, pause overlay, and gym result overlay widgets."""

import math

from kivy.graphics import Color, Rectangle
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from quick_herbalist.localization import _
from quick_herbalist.run import SCREEN_H, SCREEN_W

WHITE = (1, 1, 1, 1)
BAR_BG = (0.2, 0.2, 0.2, 1)
HERO_HP_COLOR = (0.2, 0.8, 0.2, 1)
ENEMY_HP_COLOR = (0.9, 0.25, 0.25, 1)
STAMINA_COLOR = (0.9, 0.8, 0.2, 1)


class StatusBar(Widget):
    """Fixed-position bar whose fill width follows a 0..1 fraction."""

    def __init__(self, x, y, width, height, color, **kwargs):
        """Create a bar at (x, y) with the given fill color."""
        super().__init__(**kwargs)
        self.pos = (x, y)
        self.size = (width, height)
        self._bar_width = width
        self._bar_height = height
        self.fraction = 1.0
        with self.canvas:
            Color(*BAR_BG)
            Rectangle(pos=(x, y), size=(width, height))
            Color(*color)
            self.fill_rect = Rectangle(pos=(x, y), size=(width, height))

    def set_fraction(self, fraction):
        """Set and apply the clamped 0..1 fill fraction."""
        self.fraction = max(0.0, min(1.0, fraction))
        self.fill_rect.size = (self._bar_width * self.fraction, self._bar_height)


class FightHud(Widget):
    """Fixed-position fight labels and health/stamina bars for both fighters."""

    def __init__(self, **kwargs):
        """Build labels, bars, and potion slot text overlay."""
        super().__init__(**kwargs)
        self.size = (SCREEN_W, SCREEN_H)
        self.pos = (0, 0)
        self.hero_label = self._make_label((10, 570), (380, 26), halign="left")
        self.enemy_label = self._make_label((410, 570), (380, 26), halign="right")
        self.hero_hp_bar = StatusBar(10, 548, 300, 16, HERO_HP_COLOR)
        self.hero_stamina_bar = StatusBar(10, 528, 300, 12, STAMINA_COLOR)
        self.enemy_hp_bar = StatusBar(490, 548, 300, 16, ENEMY_HP_COLOR)
        self.enemy_stamina_bar = StatusBar(490, 528, 300, 12, STAMINA_COLOR)
        for bar in (
            self.hero_hp_bar,
            self.hero_stamina_bar,
            self.enemy_hp_bar,
            self.enemy_stamina_bar,
        ):
            self.add_widget(bar)
        self.slot_label = self._make_label((200, 84), (400, 30), halign="center")

    def _make_label(self, pos, size, halign):
        """Create and attach one white HUD label."""
        label = Label(
            text="",
            font_size=18,
            color=WHITE,
            pos=pos,
            size=size,
            halign=halign,
        )
        self.add_widget(label)
        return label

    def update(self, fight, enemy_name, slot_text):
        """Refresh all labels and bars from the current fight state."""
        self.hero_label.text = self._status_text(_("Hero"), fight.hero)
        self.enemy_label.text = self._status_text(enemy_name, fight.enemy)
        self.hero_hp_bar.set_fraction(fight.hero.hp / fight.hero.max_hp)
        self.hero_stamina_bar.set_fraction(fight.hero.stamina / fight.hero.max_stamina)
        self.enemy_hp_bar.set_fraction(fight.enemy.hp / fight.enemy.max_hp)
        self.enemy_stamina_bar.set_fraction(fight.enemy.stamina / fight.enemy.max_stamina)
        self.slot_label.text = slot_text

    @staticmethod
    def _status_text(name, fighter):
        """Format one fighter's name, HP, and stamina for the HUD."""
        return f"{name}  {_('HP')}: {math.ceil(fighter.hp)}  {_('Stamina')}: {int(fighter.stamina)}"


class FightPauseOverlay(Widget):
    """Full-screen pause overlay with Resume and Abandon buttons."""

    def __init__(self, on_resume, on_abandon, **kwargs):
        """Build the overlay; callbacks fire on button release."""
        super().__init__(**kwargs)
        self.size = (SCREEN_W, SCREEN_H)
        self.pos = (0, 0)
        with self.canvas:
            Color(0, 0, 0, 0.75)
            Rectangle(pos=(0, 0), size=(SCREEN_W, SCREEN_H))
        self.title_label = Label(
            text=_("Paused"),
            font_size=44,
            color=WHITE,
            size=(400, 60),
            pos=(200, 360),
            halign="center",
        )
        self.add_widget(self.title_label)
        self.resume_btn = self._make_button(_("Resume"), 290, (220, 50, 50))
        self.resume_btn.bind(on_release=lambda *_args: on_resume())
        self.abandon_btn = self._make_button(_("Abandon"), 220, (220, 50, 50))
        self.abandon_btn.bind(on_release=lambda *_args: on_abandon())

    def on_touch_down(self, touch):
        """Let buttons handle touches; swallow all other touches while paused."""
        super().on_touch_down(touch)
        return True

    def _make_button(self, text, y, size):
        """Create, position, and attach one overlay button."""
        button = Button(
            text=text,
            font_size=22,
            size_hint=(None, None),
            size=size,
            pos=((SCREEN_W - size[0]) / 2, y),
        )
        self.add_widget(button)
        return button


class FightResultOverlay(Widget):
    """Gym fight result overlay with one button back to the game menu."""

    def __init__(self, title, detail, on_back, **kwargs):
        """Build the overlay with title, detail text, and back button."""
        super().__init__(**kwargs)
        self.size = (SCREEN_W, SCREEN_H)
        self.pos = (0, 0)
        with self.canvas:
            Color(0, 0, 0, 0.85)
            Rectangle(pos=(0, 0), size=(SCREEN_W, SCREEN_H))
        self.title_label = Label(
            text=title,
            font_size=44,
            color=WHITE,
            size=(500, 60),
            pos=(150, 400),
            halign="center",
        )
        self.add_widget(self.title_label)
        self.detail_label = Label(
            text=detail,
            font_size=24,
            color=WHITE,
            size=(500, 40),
            pos=(150, 340),
            halign="center",
        )
        self.add_widget(self.detail_label)
        self.back_btn = Button(
            text=_("Back to Game Menu"),
            font_size=22,
            size_hint=(None, None),
            size=(260, 50),
            pos=((SCREEN_W - 260) / 2, 240),
        )
        self.back_btn.bind(on_release=lambda *_args: on_back())
        self.add_widget(self.back_btn)

    def on_touch_down(self, touch):
        """Let the back button handle touches; swallow all others on the overlay."""
        super().on_touch_down(touch)
        return True
