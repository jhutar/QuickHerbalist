"""Tests for greenhouse geometry, placement sanitizing, and render ordering."""

from quick_herbalist.greenhouse import (
    GREENHOUSE_HEIGHT,
    GREENHOUSE_WIDTH,
    HALF_FLOWER,
    center_position,
    clamp_center,
    is_valid_position,
    render_order,
    sanitize_placements,
)


def test_clamp_center_keeps_whole_flower_inside_rectangle():
    """Clamping pushes centers away from the edges by half a flower."""
    assert clamp_center(-10, -20) == (HALF_FLOWER, HALF_FLOWER)
    assert clamp_center(1000, 1000) == (
        GREENHOUSE_WIDTH - HALF_FLOWER,
        GREENHOUSE_HEIGHT - HALF_FLOWER,
    )
    assert clamp_center(100, 200) == (100.0, 200.0)


def test_is_valid_position_requires_whole_sprite_inside_and_finite_numbers():
    """Positions at edges or half outside and non-numeric values are invalid."""
    assert is_valid_position(HALF_FLOWER, HALF_FLOWER)
    assert not is_valid_position(0, 100)
    assert not is_valid_position(100, GREENHOUSE_HEIGHT)
    assert not is_valid_position(float("nan"), 100)
    assert not is_valid_position(True, 100)
    assert not is_valid_position("100", 100)


def test_sanitize_placements_centers_bad_coords_and_drops_bad_entries():
    """Malformed entries drop; entries with bad coords move to the rectangle center."""
    raw = [
        {"sprite": "dandelion_sprite", "x": 100, "y": 150},
        {"sprite": "bluebell_sprite", "x": -5, "y": 150},
        {"sprite": "violet_sprite", "x": "bad", "y": 150},
        "not-a-dict",
        {"x": 100, "y": 100},
        {"sprite": "unknown_sprite", "x": 100, "y": 100},
    ]

    placements = sanitize_placements(
        raw, known_sprites={"dandelion_sprite", "bluebell_sprite", "violet_sprite"}
    )

    center = center_position()
    assert placements == [
        {"sprite": "dandelion_sprite", "x": 100.0, "y": 150.0},
        {"sprite": "bluebell_sprite", "x": center[0], "y": center[1]},
        {"sprite": "violet_sprite", "x": center[0], "y": center[1]},
    ]


def test_sanitize_placements_non_list_resets_to_empty():
    """A corrupted non-list greenhouse value falls back to an empty list."""
    assert sanitize_placements({"sprite": "dandelion_sprite"}) == []
    assert sanitize_placements(None) == []
    assert sanitize_placements([]) == []


def test_render_order_puts_higher_y_behind_and_keeps_saved_ties():
    """Higher Y draws behind; equal Y keeps saved list order."""
    first = {"sprite": "a", "x": 100, "y": 200}
    second = {"sprite": "b", "x": 100, "y": 200}
    third = {"sprite": "c", "x": 100, "y": 300}

    assert render_order([first, second, third]) == [third, first, second]
