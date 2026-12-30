"""First-seen entity tutorial hints: per-type content and the pause popup box.

The scene (game.scene.GameView) decides *when* a hint is due and owns the
pause/queue; this module only carries the hint text per entity type and the
HintBox widget that renders one hint.
"""

from kivy.graphics import Color, Rectangle
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from quick_herbalist.game.widgets import SCREEN_H, SCREEN_W
from quick_herbalist.localization import _
from quick_herbalist.run import get_entity_type

# Keys that dismiss an open hint box (Kivy key names, see kivy.core.window
# keycodes: Esc is 'escape', Space is 'spacebar').
HINT_CLOSE_KEYS = ("escape", "enter", "spacebar")


def _entity_hint_content():
    """Return entity hint content keyed by the registry's hint key."""
    return {
        "entity_hint_flower": (
            _("Flower"),
            _("Flowers are collectible. Run through them to add them to your harvest."),
        ),
        "entity_hint_stone": (
            _("Stone"),
            _(
                "Stones are obstacles you need to avoid. "
                "If you run into them, your mission is over."
            ),
        ),
        "entity_hint_rock": (
            _("Rock"),
            _(
                "Rocks are huge obstacles you cannot pass. "
                "If you run into them, your mission is over."
            ),
        ),
        "entity_hint_spider": (
            _("Spider"),
            _("Spiders crawl toward you. Touching one starts a fight."),
        ),
        "entity_hint_hill": (
            _("Hill"),
            _("Hills are safe, but they slow you down while you run through them."),
        ),
    }


# Fixed box geometry (screen is fixed size, see widgets.SCREEN_W/SCREEN_H).
BOX_W = 500
BOX_H = 220
BOX_X = (SCREEN_W - BOX_W) / 2
BOX_Y = (SCREEN_H - BOX_H) / 2
IMAGE_SIZE = 96
CLOSE_BTN_SIZE = 48

_TITLE_FONT = 28
_DESC_FONT = 18
_WHITE = (1, 1, 1, 1)
# Opaque fill so hint text never sits on top of the game scene.
_BG = (0.1, 0.1, 0.1, 1.0)


def hint_text(entity_type):
    """Return the localized (title, description) pair for an entity type."""
    entry = get_entity_type(entity_type)
    return _entity_hint_content()[entry.hint_key]


def fight_hint_text():
    """Return the localized (title, description) pair for the first-time fight hint."""
    return (
        _("Fight"),
        "\n".join(
            (
                _("Defeat the enemy."),
                _("Move: WASD/arrows, Strike: Space"),
                _("Block: Shift, Potions: 1-3"),
                _("Pause: Esc"),
            )
        ),
    )


def potions_hint_text():
    """Return the localized (title, description) pair for the first-time potions hint."""
    return (
        _("Brewing Potions"),
        "\n".join(
            (
                _("Browse recipes with the arrows."),
                _("Click or drag flowers into the cauldron."),
                _("Click an ingredient in the cauldron to remove it."),
                _("Drag the spoon onto the cauldron to brew."),
                _("Equip up to 3 potions in the bottom slots for your run."),
            )
        ),
    )


class HintBox(Widget):
    """Centered tutorial popup for one entity, shown while the run is paused.

    Layout: solid dark background filling the box, entity image left,
    title upper-right, description lower-right, cross button in the
    upper-right corner. Closes via the cross button or keyboard
    (Esc/Enter/Space, handled by the scene); any other touch is swallowed
    while open so no game input gets through.
    """

    def __init__(
        self,
        sprite_manager,
        sprite_name,
        title,
        description,
        on_close,
        box_w=BOX_W,
        box_h=BOX_H,
        image_size=IMAGE_SIZE,
        title_font=_TITLE_FONT,
        desc_font=_DESC_FONT,
        desc_valign="bottom",
        **kwargs,
    ):
        """Build the box for one entity; on_close fires once when it is dismissed."""
        super().__init__(**kwargs)
        self.size = (SCREEN_W, SCREEN_H)  # full screen: catches all input
        self.pos = (0, 0)
        self._on_close = on_close
        box_x = (SCREEN_W - box_w) / 2
        box_y = (SCREEN_H - box_h) / 2
        self.box_rect = (box_x, box_y, box_w, box_h)
        self.close_rect = (
            box_x + box_w - CLOSE_BTN_SIZE - 10,
            box_y + box_h - CLOSE_BTN_SIZE - 10,
            CLOSE_BTN_SIZE,
            CLOSE_BTN_SIZE,
        )
        # Solid background behind the box for text readability.
        self.bg_rect = self.box_rect
        with self.canvas:
            Color(*_BG)
            Rectangle(pos=self.bg_rect[:2], size=self.bg_rect[2:4])

        self.image = sprite_manager.get(sprite_name)
        self.image.pos = (box_x + 20, box_y + (box_h - image_size) / 2)
        self.image.size = (image_size, image_size)
        self.add_widget(self.image)

        text_x = box_x + image_size + 40
        text_width = box_w - image_size - 60
        title_size = (text_width, 60)
        self.add_widget(
            Label(
                text=title,
                font_size=title_font,
                color=_WHITE,
                halign="right",
                valign="bottom",
                size=title_size,
                text_size=title_size,
                pos=(text_x, box_y + box_h - 70),
            )
        )
        desc_size = (text_width, box_h - 100)
        self.add_widget(
            Label(
                text=description,
                font_size=desc_font,
                color=_WHITE,
                halign="right",
                valign=desc_valign,
                wrap=True,
                size=desc_size,
                text_size=desc_size,
                pos=(text_x, box_y + 10),
            )
        )
        self.add_widget(
            Label(
                text="✕",
                font_size=_TITLE_FONT,
                color=_WHITE,
                size=self.close_rect[2:4],
                pos=self.close_rect[0:2],
            )
        )

    def on_touch_down(self, touch):
        """Close on touch of the cross; swallow all other touches."""
        if self._touch_in(touch.pos, self.close_rect):
            self._on_close()
        return True  # cross closes; everything else is consumed without dismissal

    @staticmethod
    def _touch_in(pos, rect):
        """Return True if the (x, y) point is inside the (x, y, w, h) rectangle."""
        x, y, w, h = rect
        return x <= pos[0] <= x + w and y <= pos[1] <= y + h
