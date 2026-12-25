"""Scene widgets: scrolling background and the player hero."""

from kivy.clock import Clock
from kivy.graphics import Rectangle
from kivy.uix.widget import Widget

# Fixed logical playfield size (window is non-resizable, see app.py).
SCREEN_W = 800
SCREEN_H = 600


def scaled_hitbox(sprite_manager, sprite_name: str, widget_size: tuple, sprite) -> tuple:
    """Scale a sprite's region-relative hitbox into widget coordinates.

    The widget stretches the sprite's first region to widget_size, so the
    hitbox offsets and size scale by widget_size / region_size.
    Returns the scaled (x, y, w, h) offsets relative to the widget pos.
    """
    region_w, region_h = sprite.frames_data[0]["w"], sprite.frames_data[0]["h"]
    hx, hy, hw, hh = sprite_manager.hitbox(sprite_name)
    scale_x = widget_size[0] / region_w
    scale_y = widget_size[1] / region_h
    return (hx * scale_x, hy * scale_y, hw * scale_x, hh * scale_y)


class Background(Widget):
    """Animated background with scrolling tiles."""

    def __init__(self, sprite_manager, background_sprite, **kwargs):
        """Initialize background with the level's grass tile sprite."""
        super().__init__(**kwargs)
        self.tile_width = 128
        self.tile_height = 128
        self.cols = int(SCREEN_W / self.tile_width) + 2
        self.rows = int(SCREEN_H / self.tile_height) + 1

        self.tiles = []

        # Retrieve grass texture region from SpriteManager
        grass_sprite = sprite_manager.get(background_sprite)
        grass_texture = grass_sprite.rect.texture
        # The tile sprite is only needed for its texture; drop it now so it
        # stops ticking at 100 Hz instead of leaking.
        grass_sprite.stop()

        with self.canvas:
            for r in range(self.rows):
                for c in range(self.cols):
                    x = c * self.tile_width
                    y = r * self.tile_height
                    rect = Rectangle(
                        texture=grass_texture,
                        pos=(x, y),
                        size=(self.tile_width, self.tile_height),
                    )
                    self.tiles.append({"pos": [x, y], "rect": rect})

    def update(self, game_speed):
        """Update tile positions for scrolling effect."""
        for tile in self.tiles:
            tile["pos"][0] -= game_speed

        for tile in self.tiles:
            if tile["pos"][0] <= -self.tile_width:
                same_row_tiles = [t for t in self.tiles if abs(t["pos"][1] - tile["pos"][1]) < 1]
                max_x = max(t["pos"][0] for t in same_row_tiles)
                tile["pos"][0] = max_x + self.tile_width

        for tile in self.tiles:
            tile["rect"].pos = (tile["pos"][0], tile["pos"][1])


class Player(Widget):
    """Player character widget."""

    def __init__(self, sprite_manager, **kwargs):
        """Initialize player with hero sprite from the given SpriteManager."""
        super().__init__(**kwargs)
        self.sprite_manager = sprite_manager
        self.size = (128, 128)
        self.pos = (SCREEN_W // 8 - 64, SCREEN_H // 2 - 64)

        self.sprite = sprite_manager.get("hero_sprite")
        self.sprite.pos = self.pos
        self.sprite.size = self.size
        self.add_widget(self.sprite)

        self._hitbox = scaled_hitbox(sprite_manager, "hero_sprite", self.size, self.sprite)
        self._collect_return_event = None

        self.bind(pos=self.update_sprite_pos)

    @property
    def hitbox_rect(self):
        """World-space collision box: player pos + the scaled hero hitbox."""
        x, y, w, h = self._hitbox
        return (self.x + x, self.y + y, w, h)

    def update_sprite_pos(self, *args):
        """Sync sprite position with widget position."""
        self.sprite.pos = self.pos

    def play_cheer(self, sprite_manager):
        """Swap the hero sprite to the victory cheer animation, keeping pos/size.

        The hitbox is recomputed from the cheer sprite so its collision box
        follows the cheer art automatically.
        """
        cheer = sprite_manager.get("cheer_sprite")
        cheer.pos = self.pos
        cheer.size = self.size
        self.sprite.stop()
        self.remove_widget(self.sprite)
        self.add_widget(cheer)
        self.sprite = cheer
        self._hitbox = scaled_hitbox(sprite_manager, "cheer_sprite", self.size, cheer)

    def play_collect(self):
        """Swap the hero to the once-off picking animation for one full loop.

        The collecting sprite restarts at frame 0; after its full playback
        time a fresh run sprite is swapped back in (a hard cut, stitching is
        intentionally not handled). Re-picking mid-animation cancels the
        pending return and restarts from the first frame. The hitbox is
        intentionally left untouched so collisions do not change mid-run.
        """
        self.cancel_collect()
        collect = self.sprite_manager.get("collecting_sprite")
        collect.pos = self.pos
        collect.size = self.size
        self.sprite.stop()
        self.remove_widget(self.sprite)
        self.add_widget(collect)
        self.sprite = collect
        self._collect_return_event = Clock.schedule_once(
            self._return_to_run, self.sprite_manager.duration("collecting_sprite")
        )

    def _return_to_run(self, dt):
        """Swap the collecting sprite back to a fresh run sprite after one loop."""
        self._collect_return_event = None
        run = self.sprite_manager.get("hero_sprite")
        run.pos = self.pos
        run.size = self.size
        self.sprite.stop()
        self.remove_widget(self.sprite)
        self.add_widget(run)
        self.sprite = run

    def cancel_collect(self):
        """Cancel a pending collect swap-back; safe when none is scheduled."""
        if self._collect_return_event is not None:
            Clock.unschedule(self._collect_return_event)
            self._collect_return_event = None

    def animate(self, dt):
        """Handle player animation (stub)."""
        # Frame animation is handled autonomously by AnimatedSprite
        pass

    def move_by(self, dy):
        """Move player vertically within bounds."""
        new_y = self.y + dy
        if new_y < 0:
            new_y = 0
        elif new_y + self.height > SCREEN_H:
            new_y = SCREEN_H - self.height
        self.y = new_y
