"""Unit tests for the resolved Frame value shared by runtime and editor."""

import pytest

from quick_herbalist.core.config_parser import get_asset_path
from quick_herbalist.core.frame import Frame, parse_region


def _frame(**overrides):
    """Build a valid Frame with optional field overrides."""
    values = {
        "atlas_id": "frame_0",
        "image": "hero.png",
        "x": 1,
        "y": 2,
        "w": 32,
        "h": 64,
        "duration_ms": 100,
    }
    values.update(overrides)
    return Frame(**values)


def test_frame_exposes_schema_fields_and_asset_path():
    """A valid Frame carries its region fields and resolves its asset path."""
    frame = _frame()
    assert frame.atlas_id == "frame_0"
    assert frame.image == "hero.png"
    assert (frame.x, frame.y, frame.w, frame.h) == (1, 2, 32, 64)
    assert frame.duration_ms == 100
    assert frame.path == get_asset_path("hero.png")


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"atlas_id": ""}, "no atlas_id"),
        ({"image": ""}, "image"),
        ({"x": -1}, "Invalid atlas region"),
        ({"w": "32"}, "Invalid atlas region"),
        ({"h": True}, "Invalid atlas region"),
        ({"duration_ms": 0}, "duration_ms"),
        ({"duration_ms": -5}, "duration_ms"),
        ({"duration_ms": None}, "duration_ms"),
    ],
    ids=[
        "empty_atlas_id",
        "empty_image",
        "negative_x",
        "non_numeric_width",
        "bool_height",
        "zero_duration",
        "negative_duration",
        "missing_duration",
    ],
)
def test_frame_rejects_malformed_fields(overrides, message):
    """Formation of a malformed Frame fails fast instead of guessing values."""
    with pytest.raises(ValueError, match=message):
        _frame(**overrides)


def test_parse_region_returns_tuple_for_valid_rect():
    """A valid atlas region list becomes an (x, y, w, h) tuple."""
    assert parse_region("frame_0", [1, 2, 30, 40]) == (1, 2, 30, 40)


@pytest.mark.parametrize(
    "region",
    [[1, 2, 3], [1, 2, 3, "4"], [1, -2, 3, 4], {"x": 1}, "invalid"],
    ids=["wrong_arity", "non_numeric", "negative", "dict", "string"],
)
def test_parse_region_rejects_malformed_rect(region):
    """Invalid raw atlas regions raise ValueError with the atlas id."""
    with pytest.raises(ValueError, match="Invalid atlas region"):
        parse_region("frame_0", region)
