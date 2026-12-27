"""Sprite config module: single owner of sprites.yaml + sprites.atlas.

Loads both files, resolves sprite names into ready frame dicts,
validates file consistency, and persists create/delete/save changes.
Game (SpriteManager) and sprite editor GUI both consume this module.
"""

import os

import yaml

from quick_herbalist.core.config_parser import (
    get_asset_path,
    load_sprites_atlas,
    load_sprites_yaml,
    save_sprites_atlas,
    save_sprites_yaml,
)


class SpriteConfigError(ValueError):
    """Raised when sprites.yaml + sprites.atlas fail validation."""


class SpriteConfig:
    """Owns sprite configuration: load, frame resolution, validation, persistence.

    A resolved frame dict always has the exact keys:
    {atlas_id, image, x, y, w, h, duration_ms}
    """

    def __init__(self, yaml_path: str = None, atlas_path: str = None):
        """Initialize with optional custom paths, defaults to assets dir."""
        self.yaml_path = yaml_path if yaml_path is not None else get_asset_path("sprites.yaml")
        self.atlas_path = atlas_path if atlas_path is not None else get_asset_path("sprites.atlas")
        self.sprites_data = {}
        self.atlas_data = {}
        self.load()

    def load(self):
        """Load both config files; missing files load as an empty config."""
        self.sprites_data = {"sprites": {}}
        self.atlas_data = {}
        if os.path.exists(self.yaml_path):
            data = load_sprites_yaml(self.yaml_path)
            if not isinstance(data, dict):
                raise ValueError(f"Invalid sprite config in {self.yaml_path}: must be a mapping")
            if "sprites" in data:
                if not isinstance(data["sprites"], dict):
                    raise ValueError(
                        f"Invalid sprite config in {self.yaml_path}: 'sprites' must be a mapping"
                    )
                self.sprites_data = data

        if os.path.exists(self.atlas_path):
            data = load_sprites_atlas(self.atlas_path)
            if not isinstance(data, dict):
                raise ValueError(f"Invalid atlas config in {self.atlas_path}: must be a mapping")
            self.atlas_data = data

    def get_sprite_list(self) -> list[str]:
        """Return sorted list of all registered sprite names."""
        return sorted(self.sprites_data.get("sprites", {}).keys())

    @staticmethod
    def _parse_region(atlas_id: str, region) -> tuple:
        """Validate an atlas region rect and return it as (x, y, w, h)."""
        if (
            not isinstance(region, list)
            or len(region) != 4
            or not all(isinstance(v, (int, float)) and v >= 0 for v in region)
        ):
            raise ValueError(f"Invalid atlas region for '{atlas_id}': {region!r}")
        return tuple(region)

    @staticmethod
    def _parse_hitbox(sprite_name: str, hitbox, region_w: float, region_h: float) -> tuple:
        """Validate a hitbox rect against its first-frame region; return (x, y, w, h)."""
        if (
            not isinstance(hitbox, list)
            or len(hitbox) != 4
            or not all(isinstance(v, (int, float)) for v in hitbox)
        ):
            raise ValueError(f"Invalid hitbox for sprite '{sprite_name}': {hitbox!r}")
        x, y, w, h = hitbox
        if x < 0 or y < 0 or w < 0 or h < 0 or x + w > region_w or y + h > region_h:
            raise ValueError(f"Hitbox for sprite '{sprite_name}' outside its region: {hitbox!r}")
        return (x, y, w, h)

    def _lookup_region(self, atlas_id: str) -> tuple:
        """Find (image, x, y, w, h) for an atlas id; raise ValueError if missing or invalid."""
        for image, regions in self.atlas_data.items():
            if not isinstance(regions, dict) or atlas_id not in regions:
                continue
            x, y, w, h = self._parse_region(atlas_id, regions[atlas_id])
            return image, x, y, w, h
        raise ValueError(f"Atlas ID '{atlas_id}' not found in {self.atlas_path}")

    def resolve_frames(self, sprite_name: str) -> list[dict]:
        """Resolve a sprite name into ready frame dicts.

        Each frame dict: {atlas_id, image, x, y, w, h, duration_ms}.
        Raises ValueError on missing sprite, empty frames, missing atlas_id,
        unknown or invalid atlas region, or missing/non-positive duration_ms.
        Never falls back to guessed values.
        """
        sprite_entry = self.sprites_data.get("sprites", {}).get(sprite_name)
        if not sprite_entry:
            raise ValueError(f"Sprite '{sprite_name}' not found in {self.yaml_path}")

        frames = sprite_entry.get("frames", [])
        if not frames:
            raise ValueError(f"No frames for sprite '{sprite_name}'")

        resolved = []
        for frame in frames:
            atlas_id = frame.get("atlas_id")
            if not atlas_id:
                raise ValueError(f"Frame of sprite '{sprite_name}' has no atlas_id")
            duration = frame.get("duration_ms")
            if not isinstance(duration, (int, float)) or duration <= 0:
                raise ValueError(
                    f"Frame '{atlas_id}' of sprite '{sprite_name}' "
                    f"has missing or non-positive duration_ms"
                )
            image, x, y, w, h = self._lookup_region(atlas_id)
            resolved.append(
                {
                    "atlas_id": atlas_id,
                    "duration_ms": duration,
                    "image": image,
                    "x": x,
                    "y": y,
                    "w": w,
                    "h": h,
                }
            )
        return resolved

    def resolve_hitbox(self, sprite_name: str) -> tuple:
        """Resolve a sprite's hitbox as a region-relative (x, y, w, h) tuple.

        A sprite without a hitbox key resolves to its full first-frame region
        (backward compatible). Raises ValueError on a missing sprite, empty
        frames, or a malformed hitbox (wrong arity, negative, or outside the
        sprite's first-frame region).
        """
        frames = self.resolve_frames(sprite_name)
        hitbox = self.sprites_data["sprites"][sprite_name].get("hitbox")
        if hitbox is None:
            return (0, 0, frames[0]["w"], frames[0]["h"])
        return self._parse_hitbox(sprite_name, hitbox, frames[0]["w"], frames[0]["h"])

    @staticmethod
    def validate(yaml_path: str, atlas_path: str) -> None:
        """Validate a sprites YAML + atlas pair by resolving every sprite and hitbox.

        Uses the same resolution path as the game. Raises SpriteConfigError on
        missing/unreadable files, malformed structure, or any sprite, frame,
        atlas region or hitbox rejected by resolution.
        """
        if not os.path.exists(yaml_path):
            raise SpriteConfigError(f"Sprite config '{yaml_path}' not found")
        if not os.path.exists(atlas_path):
            raise SpriteConfigError(f"Atlas config '{atlas_path}' not found")
        try:
            config = SpriteConfig(yaml_path, atlas_path)
            for sprite_name in config.get_sprite_list():
                config.resolve_frames(sprite_name)
                config.resolve_hitbox(sprite_name)
        except SpriteConfigError:
            raise
        except (OSError, yaml.YAMLError, ValueError, TypeError, AttributeError) as exc:
            raise SpriteConfigError(str(exc)) from exc

    def create_sprite(self, sprite_name: str) -> bool:
        """Create a new empty sprite entry.

        Returns True on success, False if name invalid or duplicate.
        """
        if not sprite_name or sprite_name in self.sprites_data["sprites"]:
            return False
        self.sprites_data["sprites"][sprite_name] = {"frames": []}
        save_sprites_yaml(self.yaml_path, self.sprites_data)
        return True

    def delete_sprite(self, sprite_name: str):
        """Delete a sprite and its associated atlas regions, then persist both files."""
        sprite_entry = self.sprites_data["sprites"].get(sprite_name)
        if sprite_entry is None:
            return

        atlas_ids = {f.get("atlas_id") for f in sprite_entry.get("frames", []) if f.get("atlas_id")}
        self.sprites_data["sprites"].pop(sprite_name, None)
        self._remove_atlas_ids(atlas_ids)
        self._save_both()

    def save_sprite_frames(self, sprite_name: str, frames: list[dict], hitbox: list = None):
        """Update a sprite's frames from working frame dicts, then persist both files.

        Working frame dicts use the resolved schema keys
        {atlas_id, duration_ms, image, x, y, w, h}.
        Old atlas regions no longer referenced are removed.

        An optional hitbox is written verbatim after validation (4 numbers,
        inside the first frame's region); a malformed hitbox raises ValueError
        before anything is mutated, so no partial write happens. With no
        hitbox argument an existing hitbox key is preserved and a sprite
        without one stays without one.
        """
        if hitbox is not None:
            if not frames:
                raise ValueError(f"Cannot save a hitbox for sprite '{sprite_name}' with no frames")
            hitbox = list(self._parse_hitbox(sprite_name, hitbox, frames[0]["w"], frames[0]["h"]))

        old_entry = self.sprites_data["sprites"].get(sprite_name, {})
        old_atlas_ids = {
            f.get("atlas_id") for f in old_entry.get("frames", []) if f.get("atlas_id")
        }
        self._remove_atlas_ids(old_atlas_ids)

        yaml_frames = [{"atlas_id": f["atlas_id"], "duration_ms": f["duration_ms"]} for f in frames]
        entry = {"frames": yaml_frames}
        if hitbox is not None:
            entry["hitbox"] = list(hitbox)
        elif "hitbox" in old_entry:
            entry["hitbox"] = old_entry["hitbox"]
        self.sprites_data["sprites"][sprite_name] = entry

        for frame in frames:
            self.atlas_data.setdefault(frame["image"], {})[frame["atlas_id"]] = [
                frame["x"],
                frame["y"],
                frame["w"],
                frame["h"],
            ]
        self._save_both()

    def _remove_atlas_ids(self, atlas_ids: set):
        """Remove the given atlas ids (and any image left empty) from in-memory atlas data."""
        for image, regions in list(self.atlas_data.items()):
            if not isinstance(regions, dict):
                continue
            for aid in list(regions.keys()):
                if aid in atlas_ids:
                    regions.pop(aid)
            if not regions:
                self.atlas_data.pop(image)

    def _save_both(self):
        """Persist in-memory YAML and atlas data to their files."""
        save_sprites_yaml(self.yaml_path, self.sprites_data)
        save_sprites_atlas(self.atlas_path, self.atlas_data)
