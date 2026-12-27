"""Scene widgets: scrolling background, entity sprite, and visual hero."""

from kivy.clock import Clock
from kivy.graphics import Rectangle
from kivy.uix.widget import Widget

from quick_herbalist.run import SCREEN_H, SCREEN_W


class Background(Widget):
    """Animated background with scrolling tiles."""

    def __init__(self, sprite_manager, background_sprite, **kwargs):
        """Initialize background with the level's tile sprite."""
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


class EntitySprite(Widget):
    """Visual widget for one run entity; it renders only, never moves itself."""

    def __init__(self, sprite_manager, sprite_name, pos, size, **kwargs):
        """Create the widget with its Sprite child at the given pos and size."""
        super().__init__(**kwargs)
        self.sprite_name = sprite_name
        self.pos = pos
        self.size = size
        self.sprite = sprite_manager.get(sprite_name)
        self.sprite.pos = pos
        self.sprite.size = size
        self.add_widget(self.sprite)
        self.bind(pos=self.update_sprite_pos)

    def update_sprite_pos(self, *args):
        """Sync sprite position with widget position."""
        self.sprite.pos = self.pos

    def stop(self):
        """Stop the child Sprite's animation clock."""
        self.sprite.stop()


class Player(Widget):
    """Visual hero widget: position sync plus collect/cheer sprite swaps."""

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
        self._collect_return_event = None

        self.bind(pos=self.update_sprite_pos)

    def update_sprite_pos(self, *args):
        """Sync sprite position with widget position."""
        self.sprite.pos = self.pos

    def play_cheer(self):
        """Swap the hero sprite to the victory cheer animation, keeping geometry."""
        cheer = self.sprite_manager.get("cheer_sprite")
        cheer.pos = self.pos
        cheer.size = self.size
        self.sprite.stop()
        self.remove_widget(self.sprite)
        self.add_widget(cheer)
        self.sprite = cheer

    def play_collect(self):
        """Swap the hero to the once-off picking animation for one full loop.

        The collecting sprite restarts at frame 0; after its full playback
        time a fresh run sprite is swapped back in (a hard cut, stitching is
        intentionally not handled). Re-picking mid-animation cancels the
        pending return and restarts from the first frame.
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
