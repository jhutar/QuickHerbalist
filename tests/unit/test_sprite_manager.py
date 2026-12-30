import sys
import types
from unittest.mock import MagicMock

import pytest

# 1. Setup mocks for Kivy BEFORE importing anything that uses it
kivy_module = types.ModuleType("kivy")
kivy_uix_module = types.ModuleType("kivy.uix")
kivy_widget_module = types.ModuleType("kivy.uix.widget")
kivy_core_module = types.ModuleType("kivy.core")
kivy_core_image_module = types.ModuleType("kivy.core.image")
kivy_clock_module = types.ModuleType("kivy.clock")
kivy_graphics_module = types.ModuleType("kivy.graphics")


# Define a real class for Widget to allow inheritance
class RealWidget:
    def __init__(self, **kwargs):
        self.canvas = MagicMock()
        self.size = (100, 100)
        self.pos = (0, 0)
        self.children = []
        self.parent = None

    def add_widget(self, *args, **kwargs):
        pass

    def remove_widget(self, *args, **kwargs):
        pass

    def bind(self, *args, **kwargs):
        pass

    def unbind(self, *args, **kwargs):
        pass

    def get_root_window(self):
        return None


kivy_widget_module.Widget = RealWidget

kivy_uix_module.widget = kivy_widget_module
kivy_module.uix = kivy_uix_module
kivy_module.core = kivy_core_module
kivy_core_module.image = kivy_core_image_module
kivy_core_module.graphics = kivy_graphics_module
kivy_module.clock = kivy_clock_module

# Setup submodules properly for the imports
sys.modules["kivy"] = kivy_module
sys.modules["kivy.uix"] = kivy_uix_module
sys.modules["kivy.uix.widget"] = kivy_widget_module
sys.modules["kivy.core"] = kivy_core_module
sys.modules["kivy.core.image"] = kivy_core_image_module
sys.modules["kivy.clock"] = kivy_clock_module
sys.modules["kivy.graphics"] = kivy_graphics_module

# Mocking Kivy components
kivy_core_image_module.Image = MagicMock()
kivy_core_image_module.Image.return_value.texture.get_region.return_value = MagicMock()

kivy_graphics_module.Rectangle = MagicMock()
kivy_graphics_module.Color = MagicMock()
kivy_graphics_module.Line = MagicMock()
kivy_clock_module.Clock = MagicMock()
kivy_clock_module.Clock.schedule_interval = MagicMock()

# 2. Import the code under test
from quick_herbalist.core.sprite_manager import SpriteManager  # noqa: E402


@pytest.fixture
def dummy_configs(tmp_path):
    yaml_file = tmp_path / "sprites.yaml"
    atlas_file = tmp_path / "sprites.atlas"
    yaml_file.write_text(
        """
sprites:
  hero_run:
    frames:
      - atlas_id: frame_0
        duration_ms: 100
      - atlas_id: frame_1
        duration_ms: 100
""",
        encoding="utf-8",
    )
    atlas_file.write_text(
        """
{
  "hero.png": {
    "frame_0": [0, 0, 32, 32],
    "frame_1": [32, 0, 32, 32]
  }
}
""",
        encoding="utf-8",
    )
    return str(yaml_file), str(atlas_file)


def test_sprite_manager_get_success(dummy_configs):
    yaml_path, atlas_path = dummy_configs
    sm = SpriteManager(yaml_path, atlas_path)
    sprite = sm.get("hero_run")
    assert sprite.sprite_name == "hero_run"
    assert len(sprite.frames_data) == 2


def test_sprite_manager_not_found(dummy_configs):
    yaml_path, atlas_path = dummy_configs
    sm = SpriteManager(yaml_path, atlas_path)
    with pytest.raises(ValueError, match="not found"):
        sm.get("non_existent")


def test_sprite_manager_no_frames(dummy_configs):
    yaml_path, atlas_path = dummy_configs
    with open(yaml_path, "w") as f:
        f.write("sprites: { hero_run: { frames: [] } }")
    sm = SpriteManager(yaml_path, atlas_path)
    with pytest.raises(ValueError, match="No frames for sprite"):
        sm.get("hero_run")


def test_animated_sprite_update(dummy_configs):
    yaml_path, atlas_path = dummy_configs
    sm = SpriteManager(yaml_path, atlas_path)
    sprite = sm.get("hero_run")
    sprite.update(0.2)
    assert sprite.current_frame_index == 1
    sprite.update(0.2)
    assert sprite.current_frame_index == 0


def test_sprite_manager_duration_sums_frame_times(dummy_configs):
    """duration() returns the full loop time: sum of frame durations in seconds."""
    yaml_path, atlas_path = dummy_configs
    sm = SpriteManager(yaml_path, atlas_path)
    assert sm.duration("hero_run") == 0.2  # two 100 ms frames


def test_sprite_manager_geometry_returns_region_and_hitbox(dummy_configs):
    """geometry() gives first-Frame region size and resolved hitbox for run scaling."""
    from quick_herbalist.run import SpriteGeometry

    yaml_path, atlas_path = dummy_configs
    sm = SpriteManager(yaml_path, atlas_path)
    assert sm.geometry("hero_run") == SpriteGeometry(
        region_size=(32, 32),
        hitbox=(0, 0, 32, 32),
    )


def test_sprite_manager_geometry_unknown_sprite_raises(dummy_configs):
    """geometry() of an unknown sprite fails fast, like get()."""
    yaml_path, atlas_path = dummy_configs
    sm = SpriteManager(yaml_path, atlas_path)
    with pytest.raises(ValueError, match="not found"):
        sm.geometry("non_existent")


def test_sprite_manager_duration_unknown_sprite_raises(dummy_configs):
    """duration() of an unknown sprite fails fast, like get()."""
    yaml_path, atlas_path = dummy_configs
    sm = SpriteManager(yaml_path, atlas_path)
    with pytest.raises(ValueError, match="not found"):
        sm.duration("non_existent")


def test_sprite_manager_default_paths(monkeypatch):
    from unittest.mock import patch

    with patch("quick_herbalist.core.sprite_manager.get_asset_path") as mock_get_asset_path:
        mock_get_asset_path.side_effect = lambda filename: f"/dummy/assets/{filename}"
        sm = SpriteManager()
        assert sm.yaml_path == "/dummy/assets/sprites.yaml"
        assert sm.atlas_path == "/dummy/assets/sprites.atlas"
        mock_get_asset_path.assert_any_call("sprites.yaml")
        mock_get_asset_path.assert_any_call("sprites.atlas")


def test_real_assets_integrity_and_instantiation():
    import os

    from quick_herbalist.core.config_parser import get_asset_path
    from quick_herbalist.core.sprite_config import SpriteConfig

    yaml_path = get_asset_path("sprites.yaml")
    atlas_path = get_asset_path("sprites.atlas")

    # 1. Assert both files exist
    assert os.path.exists(yaml_path), f"sprites.yaml does not exist at {yaml_path}"
    assert os.path.exists(atlas_path), f"sprites.atlas does not exist at {atlas_path}"

    # 2. Assert they are consistent and valid
    SpriteConfig.validate(yaml_path, atlas_path)

    # 3. Assert SpriteManager successfully instantiates and loads them by default
    sm = SpriteManager()
    assert sm.yaml_path == yaml_path
    assert sm.atlas_path == atlas_path

    # 4. Assert we can query all defined sprites and receive valid widgets
    for sprite_name in sm.config.get_sprite_list():
        sprite = sm.get(sprite_name)
        assert sprite is not None
        assert sprite.sprite_name == sprite_name


def test_cheer_sprite_uses_dedicated_art_not_hero_frames():
    """Cheer animation must not regress to the hero run-frame placeholder."""
    from quick_herbalist.core.sprite_config import SpriteConfig

    config = SpriteConfig()
    hero_ids = {frame.atlas_id for frame in config.resolve_frames("hero_sprite")}
    cheer_ids = {frame.atlas_id for frame in config.resolve_frames("cheer_sprite")}
    assert cheer_ids.isdisjoint(hero_ids)
    assert all(not atlas_id.startswith("hero_frame_") for atlas_id in cheer_ids)


def test_cracking_sprite_uses_four_64px_frames():
    """Cracking land sprite maps all four 64x64 frames of cracking.png."""
    from quick_herbalist.core.sprite_config import SpriteConfig

    config = SpriteConfig()
    frames = config.resolve_frames("cracking_sprite")
    assert len(frames) == 4
    assert {frame.image for frame in frames} == {"cracking.png"}
    assert all(frame.w == 64 and frame.h == 64 for frame in frames)
    assert [frame.atlas_id for frame in frames] == [
        "cracking_sprite_0",
        "cracking_sprite_1",
        "cracking_sprite_2",
        "cracking_sprite_3",
    ]


def test_atlas_images_carry_alpha_channel():
    """Every atlas image must be RGBA: palette-mode PNGs render opaque in Kivy.

    Regression: hero-collecting.png shipped as palette (P) mode and its
    background showed up solid in-game despite a transparent palette index.
    """
    import json

    from PIL import Image

    from quick_herbalist.core.config_parser import get_asset_path

    with open(get_asset_path("sprites.atlas")) as fh:
        atlas = json.load(fh)
    assert atlas, "atlas must list at least one image"
    for image_name in atlas:
        with Image.open(get_asset_path(image_name)) as image:
            assert image.mode == "RGBA", f"{image_name} is {image.mode}, must be RGBA"


def test_animated_sprite_keeps_widget_size_on_frame_reload(dummy_configs):
    """Frame reloads must not clobber a caller-set widget size; the rect follows it."""
    yaml_path, atlas_path = dummy_configs
    sm = SpriteManager(yaml_path, atlas_path)
    sprite = sm.get("hero_run")
    sprite.size = (48, 48)
    sprite._load_frame(0)
    assert sprite.size == (48, 48)
    assert sprite.rect.size == (48, 48)


def test_sprite_manager_get_passes_resolved_hitbox_to_sprite(tmp_path):
    """get() hands the sprite its region-relative hitbox for debug drawing."""
    yaml_file = tmp_path / "sprites.yaml"
    atlas_file = tmp_path / "sprites.atlas"
    yaml_file.write_text(
        """
sprites:
  hero_run:
    frames:
      - atlas_id: frame_0
        duration_ms: 100
    hitbox: [4, 8, 16, 24]
""",
        encoding="utf-8",
    )
    atlas_file.write_text(
        '{"hero.png": {"frame_0": [0, 0, 32, 32]}}',
        encoding="utf-8",
    )
    sm = SpriteManager(str(yaml_file), str(atlas_file))

    assert sm.get("hero_run")._hitbox == (4, 8, 16, 24)
