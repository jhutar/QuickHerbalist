"""Game-side sprite access: hands out AnimatedSprites built from resolved frames."""

from quick_herbalist.core.animated_sprite import AnimatedSprite
from quick_herbalist.core.config_parser import get_asset_path
from quick_herbalist.core.sprite_config import SpriteConfig
from quick_herbalist.run import SpriteGeometry


class SpriteManager:
    """Manage sprite definitions for the game.

    Frame resolution and config access are delegated to SpriteConfig;
    this class only wraps resolved frames in AnimatedSprite widgets.
    """

    def __init__(self, yaml_path: str = None, atlas_path: str = None):
        """Initialize SpriteManager with optional custom paths."""
        self.yaml_path = yaml_path if yaml_path is not None else get_asset_path("sprites.yaml")
        self.atlas_path = atlas_path if atlas_path is not None else get_asset_path("sprites.atlas")
        self.config = SpriteConfig(self.yaml_path, self.atlas_path)

    def names(self) -> set[str]:
        """Return the set of sprite names available in the sprite config."""
        return set(self.config.get_sprite_list())

    def get(self, sprite_name: str) -> AnimatedSprite:
        """Build an AnimatedSprite from frames and hitbox resolved for the given name."""
        frames = self.config.resolve_frames(sprite_name)
        hitbox = self.config.resolve_hitbox(sprite_name, frames)
        return AnimatedSprite(sprite_name, frames, hitbox=hitbox)

    def hitbox(self, sprite_name: str) -> tuple:
        """Return the sprite's region-relative hitbox (x, y, w, h)."""
        return self.config.resolve_hitbox(sprite_name)

    def duration(self, sprite_name: str) -> float:
        """Return the sprite's full playback time in seconds (one loop)."""
        frames = self.config.resolve_frames(sprite_name)
        return sum(frame.duration_ms for frame in frames) / 1000.0

    def geometry(self, sprite_name: str) -> SpriteGeometry:
        """Return first-Frame region size and hitbox data for collision scaling."""
        frames = self.config.resolve_frames(sprite_name)
        return SpriteGeometry(
            region_size=(frames[0].w, frames[0].h),
            hitbox=self.config.resolve_hitbox(sprite_name, frames),
        )
