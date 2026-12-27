"""Resolved Frame value shared by the runtime and the SpriteManager GUI.

Owns the Frame schema, validation, atlas region parsing, asset path lookup,
and Kivy texture-region loading so callers never read raw frame dict keys.
"""

from dataclasses import dataclass

from quick_herbalist.core.config_parser import get_asset_path


def parse_region(atlas_id: str, region) -> tuple:
    """Validate an atlas region rect and return it as (x, y, w, h)."""
    if (
        not isinstance(region, list)
        or len(region) != 4
        or not all(
            isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 for v in region
        )
    ):
        raise ValueError(f"Invalid atlas region for '{atlas_id}': {region!r}")
    return tuple(region)


@dataclass(frozen=True)
class Frame:
    """One validated Frame: atlas reference, image region, and playback duration."""

    atlas_id: str
    image: str
    x: int | float
    y: int | float
    w: int | float
    h: int | float
    duration_ms: int | float

    def __post_init__(self):
        """Validate schema invariants; raise ValueError on malformed Frame fields."""
        if not isinstance(self.atlas_id, str) or not self.atlas_id:
            raise ValueError("Frame has no atlas_id")
        if not isinstance(self.image, str) or not self.image:
            raise ValueError("Frame image must be a non-empty string")
        parse_region(self.atlas_id, [self.x, self.y, self.w, self.h])
        if (
            not isinstance(self.duration_ms, (int, float))
            or isinstance(self.duration_ms, bool)
            or self.duration_ms <= 0
        ):
            raise ValueError(f"Frame '{self.atlas_id}' has missing or non-positive duration_ms")

    @property
    def path(self) -> str:
        """Absolute asset path of this Frame's image."""
        return get_asset_path(self.image)

    def texture(self):
        """Load and return this Frame's Kivy texture region."""
        from kivy.core.image import Image as CoreImage

        core_img = CoreImage(self.path)
        return core_img.texture.get_region(self.x, self.y, self.w, self.h)
