"""Greenhouse layout geometry and placement validation helpers."""

import logging
import math

logger = logging.getLogger(__name__)

# Fixed greenhouse canvas in screen pixels; flowers use the in-game sprite size.
GREENHOUSE_WIDTH = 620
GREENHOUSE_HEIGHT = 450
FLOWER_SIZE = 64
HALF_FLOWER = FLOWER_SIZE / 2


def center_position():
    """Return the center point of the greenhouse rectangle."""
    return (GREENHOUSE_WIDTH / 2, GREENHOUSE_HEIGHT / 2)


def is_valid_position(x, y):
    """Return whether (x, y) is a finite sprite center that stays inside the rectangle."""
    if not _is_number(x) or not _is_number(y):
        return False
    return (
        HALF_FLOWER <= x <= GREENHOUSE_WIDTH - HALF_FLOWER
        and HALF_FLOWER <= y <= GREENHOUSE_HEIGHT - HALF_FLOWER
    )


def clamp_center(x, y):
    """Clamp a sprite center so the whole flower stays inside the greenhouse rectangle."""
    min_x = HALF_FLOWER
    max_x = GREENHOUSE_WIDTH - HALF_FLOWER
    min_y = HALF_FLOWER
    max_y = GREENHOUSE_HEIGHT - HALF_FLOWER
    return (min(max(float(x), min_x), max_x), min(max(float(y), min_y), max_y))


def sanitize_placements(raw, known_sprites=None):
    """Return clean placement dicts, dropping bad entries and centering bad coords."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        logger.warning("Greenhouse data is not a list (got %s); resetting", type(raw).__name__)
        return []
    placements = []
    for entry in raw:
        if not isinstance(entry, dict):
            logger.warning("Skipping greenhouse entry that is not a dict: %r", entry)
            continue
        sprite_name = entry.get("sprite")
        if not isinstance(sprite_name, str) or not sprite_name:
            logger.warning("Skipping greenhouse entry without a valid sprite: %r", entry)
            continue
        if known_sprites is not None and sprite_name not in known_sprites:
            logger.warning("Skipping unknown greenhouse sprite '%s'", sprite_name)
            continue
        x = entry.get("x")
        y = entry.get("y")
        if not is_valid_position(x, y):
            logger.warning(
                "Greenhouse sprite '%s' has invalid position (%r, %r); centering",
                sprite_name,
                x,
                y,
            )
            x, y = center_position()
        placements.append({"sprite": sprite_name, "x": float(x), "y": float(y)})
    return placements


def render_order(placements):
    """Return placements ordered back to front: higher y first, saved order breaks ties."""
    return sorted(placements, key=lambda placement: -placement["y"])


def _is_number(value):
    """Return whether value is a finite int/float that is not a bool."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
