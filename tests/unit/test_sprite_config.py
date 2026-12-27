"""Unit tests for the core SpriteConfig module (load, resolve, validate, persist)."""

import json

import pytest
import yaml

from quick_herbalist.core.sprite_config import SpriteConfig, SpriteConfigError


@pytest.fixture
def config_files(tmp_path):
    """Create a valid sprites.yaml and sprites.atlas pair in a temp dir."""
    yaml_path = tmp_path / "sprites.yaml"
    atlas_path = tmp_path / "sprites.atlas"
    yaml_path.write_text(
        """
sprites:
  hero_run:
    frames:
      - atlas_id: frame_0
        duration_ms: 100
      - atlas_id: frame_1
        duration_ms: 200
""",
        encoding="utf-8",
    )
    atlas_path.write_text(
        json.dumps({"hero.png": {"frame_0": [0, 0, 32, 32], "frame_1": [32, 0, 32, 32]}}),
        encoding="utf-8",
    )
    return str(yaml_path), str(atlas_path)


@pytest.fixture
def config(config_files):
    """SpriteConfig loaded from the temp config files."""
    yaml_path, atlas_path = config_files
    return SpriteConfig(yaml_path, atlas_path)


def test_load_missing_files_yields_empty_config(tmp_path):
    config = SpriteConfig(str(tmp_path / "none.yaml"), str(tmp_path / "none.atlas"))
    assert config.sprites_data == {"sprites": {}}
    assert config.atlas_data == {}
    assert config.get_sprite_list() == []


def test_get_sprite_list_sorted(config):
    assert config.get_sprite_list() == ["hero_run"]


def test_resolve_frames_success(config):
    frames = config.resolve_frames("hero_run")
    assert frames == [
        {
            "atlas_id": "frame_0",
            "duration_ms": 100,
            "image": "hero.png",
            "x": 0,
            "y": 0,
            "w": 32,
            "h": 32,
        },
        {
            "atlas_id": "frame_1",
            "duration_ms": 200,
            "image": "hero.png",
            "x": 32,
            "y": 0,
            "w": 32,
            "h": 32,
        },
    ]


def test_resolve_hitbox_explicit(config_files):
    """A sprite with a hitbox key resolves it region-relative."""
    yaml_path, atlas_path = config_files
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(
            {
                "sprites": {
                    "hero_run": {
                        "hitbox": [4, 2, 20, 10],
                        "frames": [{"atlas_id": "frame_0", "duration_ms": 100}],
                    }
                }
            },
            f,
        )
    config = SpriteConfig(yaml_path, atlas_path)

    assert config.resolve_hitbox("hero_run") == (4, 2, 20, 10)


def test_resolve_hitbox_defaults_to_full_region(config):
    """A sprite without a hitbox resolves to its full first-frame region."""
    assert config.resolve_hitbox("hero_run") == (0, 0, 32, 32)


@pytest.mark.parametrize(
    ("hitbox", "expected_error"),
    [
        ([4, 2, 20], "Invalid hitbox"),  # wrong arity
        ([-1, 0, 20, 10], "outside its region"),  # negative offset
        ([0, 0, 40, 10], "outside its region"),  # wider than the region
        ([0, 0, 20, 33], "outside its region"),  # taller than the region
    ],
    ids=["wrong_arity", "negative_offset", "too_wide", "too_tall"],
)
def test_resolve_hitbox_malformed_raises(config_files, hitbox, expected_error):
    """A malformed hitbox fails fast at resolve time, never silently."""
    yaml_path, atlas_path = config_files
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(
            {
                "sprites": {
                    "hero_run": {
                        "hitbox": hitbox,
                        "frames": [{"atlas_id": "frame_0", "duration_ms": 100}],
                    }
                }
            },
            f,
        )
    config = SpriteConfig(yaml_path, atlas_path)

    with pytest.raises(ValueError, match=expected_error):
        config.resolve_hitbox("hero_run")


def test_resolve_hitbox_unknown_sprite_raises(config):
    """A hitbox for a missing sprite raises, like resolve_frames."""
    with pytest.raises(ValueError, match="not found"):
        config.resolve_hitbox("non_existent")


@pytest.mark.parametrize(
    ("sprite", "yaml_data", "atlas_data", "expected_error"),
    [
        ("non_existent", None, None, "not found"),  # sprite missing from yaml
        (
            "hero_run",
            {"sprites": {"hero_run": {"frames": []}}},
            None,
            "No frames for sprite",
        ),  # sprite with an empty frame list
        (
            "hero_run",
            {"sprites": {"hero_run": {"frames": [{"duration_ms": 100}]}}},
            None,
            "no atlas_id",
        ),  # frame without atlas_id
        (
            "hero_run",
            None,
            {"hero.png": {}},
            "not found",
        ),  # unknown atlas region: raise, never fall back to a guessed image
        (
            "hero_run",
            None,
            {"hero.png": {"frame_0": [0, 0, 32]}},
            "Invalid atlas region",
        ),  # atlas rect with the wrong number of values
        (
            "hero_run",
            None,
            {"hero.png": {"frame_0": [0, -1, 32, 32]}},
            "Invalid atlas region",
        ),  # atlas rect with a negative coordinate
        (
            "hero_run",
            None,
            {"hero.png": {"frame_0": [0, 0, 32, "x"]}},
            "Invalid atlas region",
        ),  # atlas rect with a non-numeric coordinate
        (
            "hero_run",
            {"sprites": {"hero_run": {"frames": [{"atlas_id": "frame_0"}]}}},
            None,
            "duration_ms",
        ),  # frame without duration_ms
        (
            "hero_run",
            {"sprites": {"hero_run": {"frames": [{"atlas_id": "frame_0", "duration_ms": 0}]}}},
            None,
            "duration_ms",
        ),  # zero duration_ms
    ],
    ids=[
        "missing_sprite",
        "no_frames",
        "frame_without_atlas_id",
        "unknown_atlas_id",
        "invalid_region",
        "negative_region",
        "non_numeric_region",
        "missing_duration_ms",
        "zero_duration_ms",
    ],
)
def test_resolve_frames_invalid_raises(config_files, sprite, yaml_data, atlas_data, expected_error):
    """Malformed sprite/frame/atlas data raises ValueError, never a guessed image."""
    yaml_path, atlas_path = config_files
    if yaml_data is not None:
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(yaml_data, f)
    if atlas_data is not None:
        with open(atlas_path, "w", encoding="utf-8") as f:
            json.dump(atlas_data, f)
    config = SpriteConfig(yaml_path, atlas_path)
    with pytest.raises(ValueError, match=expected_error):
        config.resolve_frames(sprite)


def _write_pair(temp_assets_dir, yaml_data, atlas_data):
    """Write a yaml/atlas pair and return (yaml_path, atlas_path) as strings.

    Each side may be a data structure (dumped) or a raw string (written verbatim).
    """
    yaml_path = temp_assets_dir / "sprites.yaml"
    atlas_path = temp_assets_dir / "sprites.atlas"
    with open(yaml_path, "w", encoding="utf-8") as f:
        if isinstance(yaml_data, str):
            f.write(yaml_data)
        else:
            yaml.dump(yaml_data, f)
    with open(atlas_path, "w", encoding="utf-8") as f:
        if isinstance(atlas_data, str):
            f.write(atlas_data)
        else:
            json.dump(atlas_data, f)
    return str(yaml_path), str(atlas_path)


@pytest.fixture
def temp_assets_dir(tmp_path):
    assets_dir = tmp_path / "assets"
    assets_dir.mkdir()
    return assets_dir


@pytest.mark.parametrize(
    ("yaml_data", "atlas_data", "expected"),
    [
        (
            {"sprites": {"hero": {"frames": [{"atlas_id": "reg1", "duration_ms": 100}]}}},
            {"img.png": {"reg1": [0, 0, 32, 32]}},
            True,
        ),  # consistent pair
        # sprite without frames is not playable
        ({"sprites": {"hero": {"frames": []}}}, {"img.png": {}}, False),
        # sprite without a frames key is not playable
        ({"sprites": {"hero": {}}}, {"img.png": {}}, False),
        # yaml refers to an atlas_id that doesn't exist in the atlas
        (
            {"sprites": {"hero": {"frames": [{"atlas_id": "missing_atlas", "duration_ms": 100}]}}},
            {"img.png": {}},
            False,
        ),
        # broken yaml
        ("invalid: yaml: : :", {}, False),
        # broken atlas json
        ({"sprites": {}}, "{invalid json}", False),
        # sprites is a list, not a dict
        ({"sprites": []}, {}, False),
        # frame without atlas_id
        (
            {"sprites": {"hero": {"frames": [{"duration_ms": 100}]}}},
            {"hero_region": {"hero_id": {}}},
            False,
        ),
        # atlas region is a dict: resolve_frames rejects it, validate must agree
        (
            {"sprites": {"hero": {"frames": [{"atlas_id": "reg1", "duration_ms": 100}]}}},
            {"img.png": {"reg1": {}}},
            False,
        ),
        # frame without duration_ms
        (
            {"sprites": {"hero": {"frames": [{"atlas_id": "reg1"}]}}},
            {"img.png": {"reg1": [0, 0, 32, 32]}},
            False,
        ),
        # duration_ms is 0
        (
            {"sprites": {"hero": {"frames": [{"atlas_id": "reg1", "duration_ms": 0}]}}},
            {"img.png": {"reg1": [0, 0, 32, 32]}},
            False,
        ),
        # atlas rect has a negative value
        (
            {"sprites": {"hero": {"frames": [{"atlas_id": "reg1", "duration_ms": 100}]}}},
            {"img.png": {"reg1": [0, -1, 32, 32]}},
            False,
        ),
        # valid hitbox inside the region
        (
            {
                "sprites": {
                    "hero": {
                        "hitbox": [1, 1, 30, 30],
                        "frames": [{"atlas_id": "reg1", "duration_ms": 100}],
                    }
                }
            },
            {"img.png": {"reg1": [0, 0, 32, 32]}},
            True,
        ),
        # hitbox with the wrong arity
        (
            {
                "sprites": {
                    "hero": {
                        "hitbox": [1, 1, 30],
                        "frames": [{"atlas_id": "reg1", "duration_ms": 100}],
                    }
                }
            },
            {"img.png": {"reg1": [0, 0, 32, 32]}},
            False,
        ),
        # hitbox with a negative offset
        (
            {
                "sprites": {
                    "hero": {
                        "hitbox": [0, -1, 32, 32],
                        "frames": [{"atlas_id": "reg1", "duration_ms": 100}],
                    }
                }
            },
            {"img.png": {"reg1": [0, 0, 32, 32]}},
            False,
        ),
        # hitbox with a negative width
        (
            {
                "sprites": {
                    "hero": {
                        "hitbox": [0, 0, -1, 32],
                        "frames": [{"atlas_id": "reg1", "duration_ms": 100}],
                    }
                }
            },
            {"img.png": {"reg1": [0, 0, 32, 32]}},
            False,
        ),
        # hitbox extending past the region edge
        (
            {
                "sprites": {
                    "hero": {
                        "hitbox": [0, 0, 33, 32],
                        "frames": [{"atlas_id": "reg1", "duration_ms": 100}],
                    }
                }
            },
            {"img.png": {"reg1": [0, 0, 32, 32]}},
            False,
        ),
    ],
    ids=[
        "success",
        "empty_frames",
        "missing_frames_key",
        "unknown_atlas_id",
        "malformed_yaml",
        "malformed_atlas",
        "sprites_not_dict",
        "frame_missing_atlas_id",
        "dict_atlas_region",
        "frame_missing_duration_ms",
        "invalid_duration",
        "invalid_atlas_rect",
        "valid_hitbox",
        "hitbox_wrong_arity",
        "hitbox_negative_offset",
        "hitbox_negative_width",
        "hitbox_outside_region",
    ],
)
def test_validate_outcome(temp_assets_dir, yaml_data, atlas_data, expected):
    """validate() succeeds for consistent pairs and raises SpriteConfigError otherwise."""
    yaml_path, atlas_path = _write_pair(temp_assets_dir, yaml_data, atlas_data)
    if expected:
        assert SpriteConfig.validate(yaml_path, atlas_path) is None
    else:
        with pytest.raises(SpriteConfigError):
            SpriteConfig.validate(yaml_path, atlas_path)


def test_validate_missing_files_raise(temp_assets_dir):
    """validate() raises when either config file does not exist."""
    yaml_path, atlas_path = _write_pair(
        temp_assets_dir,
        {"sprites": {}},
        {"img.png": {}},
    )
    missing_yaml = str(temp_assets_dir / "missing.yaml")
    missing_atlas = str(temp_assets_dir / "missing.atlas")
    with pytest.raises(SpriteConfigError, match="not found"):
        SpriteConfig.validate(missing_yaml, atlas_path)
    with pytest.raises(SpriteConfigError, match="not found"):
        SpriteConfig.validate(yaml_path, missing_atlas)


def test_create_sprite_success(config):
    assert config.create_sprite("new_sprite") is True
    assert "new_sprite" in config.sprites_data["sprites"]
    assert config.sprites_data["sprites"]["new_sprite"] == {"frames": []}

    # Persisted to the yaml file
    with open(config.yaml_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    assert "new_sprite" in data["sprites"]


def test_create_sprite_duplicate_or_invalid(config):
    assert config.create_sprite("hero_run") is False
    assert config.create_sprite("") is False


def test_delete_sprite_cleans_atlas(config):
    config.delete_sprite("hero_run")
    assert "hero_run" not in config.sprites_data["sprites"]
    assert config.atlas_data == {}

    with open(config.atlas_path, encoding="utf-8") as f:
        assert json.load(f) == {}


def test_delete_unknown_sprite_is_noop(config):
    config.delete_sprite("non_existent")
    assert "hero_run" in config.sprites_data["sprites"]


def test_save_sprite_frames_persists_both_files(config):
    frames = [
        {
            "atlas_id": "frame_0",
            "duration_ms": 100,
            "image": "hero.png",
            "x": 0,
            "y": 0,
            "w": 32,
            "h": 32,
        },
        {
            "atlas_id": "frame_1",
            "duration_ms": 150,
            "image": "hero.png",
            "x": 32,
            "y": 0,
            "w": 32,
            "h": 32,
        },
    ]
    config.save_sprite_frames("hero_run", frames)

    with open(config.yaml_path, encoding="utf-8") as f:
        yaml_data = yaml.safe_load(f)
    saved_frames = yaml_data["sprites"]["hero_run"]["frames"]
    assert saved_frames == [
        {"atlas_id": "frame_0", "duration_ms": 100},
        {"atlas_id": "frame_1", "duration_ms": 150},
    ]

    with open(config.atlas_path, encoding="utf-8") as f:
        atlas_data = json.load(f)
    assert atlas_data["hero.png"]["frame_1"] == [32, 0, 32, 32]


def test_save_sprite_frames_removes_old_atlas_ids(config):
    frames = [
        {
            "atlas_id": "brand_new",
            "duration_ms": 100,
            "image": "other.png",
            "x": 5,
            "y": 6,
            "w": 10,
            "h": 12,
        },
    ]
    config.save_sprite_frames("hero_run", frames)

    # Old frame_0/frame_1 regions and their image are gone
    assert "hero.png" not in config.atlas_data
    assert config.atlas_data["other.png"]["brand_new"] == [5, 6, 10, 12]


def test_save_sprite_frames_preserves_hitbox(config_files):
    """Saving frames must not drop the sprite's hitbox key."""
    yaml_path, atlas_path = config_files
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(
            {
                "sprites": {
                    "hero_run": {
                        "hitbox": [2, 3, 4, 5],
                        "frames": [{"atlas_id": "frame_0", "duration_ms": 100}],
                    }
                }
            },
            f,
        )
    config = SpriteConfig(yaml_path, atlas_path)
    frames = [
        {
            "atlas_id": "frame_0",
            "duration_ms": 100,
            "image": "hero.png",
            "x": 0,
            "y": 0,
            "w": 32,
            "h": 32,
        },
    ]

    config.save_sprite_frames("hero_run", frames)

    with open(yaml_path, encoding="utf-8") as f:
        saved = yaml.safe_load(f)
    assert saved["sprites"]["hero_run"]["hitbox"] == [2, 3, 4, 5]
    assert saved["sprites"]["hero_run"]["frames"] == [{"atlas_id": "frame_0", "duration_ms": 100}]


def test_save_sprite_frames_without_hitbox_adds_none(config):
    """A sprite without a hitbox stays without one after saving frames."""
    config.save_sprite_frames(
        "hero_run",
        [
            {
                "atlas_id": "frame_0",
                "duration_ms": 100,
                "image": "hero.png",
                "x": 0,
                "y": 0,
                "w": 32,
                "h": 32,
            }
        ],
    )
    assert "hitbox" not in config.sprites_data["sprites"]["hero_run"]


def _frames_for_hero_run():
    """Resolved working frame dicts for the hero_run fixture sprite."""
    return [
        {
            "atlas_id": "frame_0",
            "duration_ms": 100,
            "image": "hero.png",
            "x": 0,
            "y": 0,
            "w": 32,
            "h": 32,
        },
        {
            "atlas_id": "frame_1",
            "duration_ms": 200,
            "image": "hero.png",
            "x": 0,
            "y": 0,
            "w": 32,
            "h": 32,
        },
    ]


def test_save_sprite_frames_round_trip_hitbox(config_files):
    """Save frames with a hitbox, reload, and resolve the identical hitbox."""
    yaml_path, atlas_path = config_files

    config = SpriteConfig(yaml_path, atlas_path)
    config.save_sprite_frames("hero_run", _frames_for_hero_run(), hitbox=[4, 7, 20, 18])

    reloaded = SpriteConfig(yaml_path, atlas_path)
    assert reloaded.resolve_hitbox("hero_run") == (4, 7, 20, 18)
    assert reloaded.sprites_data["sprites"]["hero_run"]["hitbox"] == [4, 7, 20, 18]


def test_save_sprite_frames_updates_hitbox(config_files):
    """Saving frames with a new hitbox replaces the previously stored one."""
    yaml_path, atlas_path = config_files
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.dump(
            {
                "sprites": {
                    "hero_run": {
                        "hitbox": [1, 1, 1, 1],
                        "frames": [{"atlas_id": "frame_0", "duration_ms": 100}],
                    }
                }
            },
            f,
        )

    config = SpriteConfig(yaml_path, atlas_path)
    config.save_sprite_frames(
        "hero_run",
        [
            {
                "atlas_id": "frame_0",
                "duration_ms": 100,
                "image": "hero.png",
                "x": 0,
                "y": 0,
                "w": 32,
                "h": 32,
            }
        ],
        hitbox=[2, 3, 4, 5],
    )

    assert config.sprites_data["sprites"]["hero_run"]["hitbox"] == [2, 3, 4, 5]


def _file_text(path):
    """Read a file verbatim for no-partial-write assertions."""
    with open(path, encoding="utf-8") as f:
        return f.read()


@pytest.mark.parametrize(
    "hitbox",
    [
        [4, 2, 20],  # wrong arity
        [-1, 0, 20, 10],  # negative offset
        [0, 0, 40, 10],  # wider than the region
        [0, 0, 20, 33],  # taller than the region
        [0, 0, -5, 10],  # negative width
        [0, 0, 20, -5],  # negative height
        [0, "2", 20, 10],  # non-numeric value
        "unparsed",  # non-list input
    ],
    ids=[
        "wrong_arity",
        "negative_offset",
        "too_wide",
        "too_tall",
        "negative_width",
        "negative_height",
        "non_numeric",
        "non_list",
    ],
)
def test_save_sprite_frames_rejects_bad_hitbox_no_partial_write(config_files, hitbox):
    """A malformed hitbox is rejected on save without touching the files."""
    yaml_path, atlas_path = config_files
    config = SpriteConfig(yaml_path, atlas_path)
    yaml_before = _file_text(yaml_path)
    atlas_before = _file_text(atlas_path)

    with pytest.raises(ValueError):
        config.save_sprite_frames("hero_run", _frames_for_hero_run(), hitbox=hitbox)

    assert _file_text(yaml_path) == yaml_before
    assert _file_text(atlas_path) == atlas_before  # no partial write
    assert config.sprites_data["sprites"]["hero_run"].get("hitbox") is None


def test_save_sprite_frames_rejects_hitbox_without_frames(config_files):
    """A hitbox cannot be stored for a sprite that has no frames to size it."""
    yaml_path, atlas_path = config_files
    config = SpriteConfig(yaml_path, atlas_path)
    config.create_sprite("empty_sprite")

    with pytest.raises(ValueError, match="no frames"):
        config.save_sprite_frames("empty_sprite", [], hitbox=[0, 0, 1, 1])
