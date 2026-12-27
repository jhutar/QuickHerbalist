"""Unit tests for the profile persistence seam's desktop YAML adapter."""

import os

import pytest
import yaml

from quick_herbalist.profile_store import ProfileStoreError, YamlProfileStore


def test_yaml_store_missing_document_returns_none(tmp_path):
    """A missing config file is reported as None, not an error."""
    store = YamlProfileStore(str(tmp_path))
    assert store.load() is None


def test_yaml_store_save_roundtrip_creates_directory(tmp_path):
    """Saving creates the config directory and writes a loadable YAML document."""
    config_dir = tmp_path / "nested" / "profile"
    store = YamlProfileStore(str(config_dir))
    document = {"active_character": "herb", "settings": {"locale": "cs"}, "characters": {}}

    store.save(document)

    assert os.path.exists(store.path)
    assert store.load() == document
    with open(store.path, encoding="utf-8") as f:
        assert yaml.safe_load(f) == document


def test_yaml_store_corrupt_yaml_raises(tmp_path):
    """A YAML parse error is surfaced as ProfileStoreError."""
    store = YamlProfileStore(str(tmp_path))
    with open(store.path, "w", encoding="utf-8") as f:
        f.write("{invalid: yaml: parsing: error:")

    with pytest.raises(ProfileStoreError):
        store.load()


def test_yaml_store_non_dict_document_raises(tmp_path):
    """A YAML document that is not a mapping is rejected."""
    store = YamlProfileStore(str(tmp_path))
    with open(store.path, "w", encoding="utf-8") as f:
        f.write("- not\n- a mapping\n")

    with pytest.raises(ProfileStoreError):
        store.load()


def test_yaml_store_write_error_raises(tmp_path):
    """A filesystem write failure is surfaced as ProfileStoreError."""
    blocking_file = tmp_path / "blocked"
    blocking_file.write_text("not a directory", encoding="utf-8")
    store = YamlProfileStore(str(blocking_file))

    with pytest.raises(ProfileStoreError):
        store.save({"active_character": None, "settings": {}, "characters": {}})
