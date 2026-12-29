"""On-screen touch controls for fights (movement, strike, block, slots, pause)."""

from kivy.uix.button import Button
from kivy.uix.widget import Widget

from quick_herbalist.localization import _
from quick_herbalist.run import SCREEN_H, SCREEN_W

DIRECTION_LABELS = {
    "up": "▲",
    "down": "▼",
    "left": "◄",
    "right": "►",
}


class FightTouchControls(Widget):
    """Touch button overlay wired to a fight and slot/pause callbacks."""

    def __init__(self, fight, on_slot, on_pause, **kwargs):
        """Build movement, action, slot, and pause buttons."""
        super().__init__(**kwargs)
        self.size = (SCREEN_W, SCREEN_H)
        self.pos = (0, 0)
        self.fight = fight
        self._on_slot = on_slot
        self._on_pause = on_pause
        self.positions = {
            "up": (100, 150),
            "down": (100, 30),
            "left": (40, 90),
            "right": (160, 90),
        }
        for direction, label in DIRECTION_LABELS.items():
            x, y = self.positions[direction]
            button = self._make_button(label, (x, y, 60, 60), 24)
            button.bind(
                on_press=lambda _btn, d=direction: self.fight.set_move(d, True),
                on_release=lambda _btn, d=direction: self.fight.set_move(d, False),
            )
        self.strike_btn = self._make_button(_("Strike"), (640, 110, 130, 90), 22)
        self.strike_btn.bind(on_press=lambda *_args: self.fight.request_strike())
        self.block_btn = self._make_button(_("Block"), (640, 25, 130, 65), 20)
        self.block_btn.bind(
            on_press=lambda *_args: self.fight.set_block(True),
            on_release=lambda *_args: self.fight.set_block(False),
        )
        for index in range(3):
            button = self._make_button(str(index + 1), (290 + index * 60, 25, 54, 40), 18)
            button.bind(on_press=lambda _btn, i=index: self._on_slot(i))
        self.pause_btn = self._make_button(_("Pause"), (735, 480, 55, 40), 12)
        self.pause_btn.bind(on_press=lambda *_args: self._on_pause())

    def _make_button(self, text, geometry, font_size):
        """Create, position, and attach one fixed-size touch button."""
        x, y, width, height = geometry
        button = Button(
            text=text,
            font_size=font_size,
            size_hint=(None, None),
            size=(width, height),
            pos=(x, y),
        )
        self.add_widget(button)
        return button
