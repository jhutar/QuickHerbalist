"""Tests for the Kivy WASM wheel pin updater (scripts/update_kivy_wheel.py)."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "update_kivy_wheel.py"
LOCK = Path(__file__).resolve().parents[2] / "web" / "kivy-wheel.lock"


def load_script():
    """Load scripts/update_kivy_wheel.py as a module."""
    spec = importlib.util.spec_from_file_location("update_kivy_wheel", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def updater():
    """Imported update_kivy_wheel script module."""
    return load_script()


def test_select_kivy_wheel_ignores_other_wheels(updater):
    """Manifest scan picks the Kivy wheel and skips unrelated packages."""
    entries = [
        "111111111111/kivy_pyspirv-0.1.0-py3-none-any.whl",
        "222222222222/kivymd-2.0.1.dev0-py3-none-any.whl",
        "333333333333/kivy-3.0.0.dev0-cp313-cp313-pyemscripten_2025_0_wasm32.whl",
    ]
    selected = updater.select_kivy_wheel(entries)
    assert selected == "333333333333/kivy-3.0.0.dev0-cp313-cp313-pyemscripten_2025_0_wasm32.whl"


def test_select_kivy_wheel_rejects_missing_or_multiple_matches(updater):
    """Manifest must contain exactly one Kivy wheel."""
    with pytest.raises(ValueError):
        updater.select_kivy_wheel(["111111111111/pillow-12.3.0.whl"])
    with pytest.raises(ValueError):
        updater.select_kivy_wheel(["a/kivy-1.whl", "b/kivy-2.whl"])


def test_render_lock_contains_url_and_checksum(updater):
    """Rendered lock is deterministic shell-sourceable key/value text."""
    text = updater.render_lock("https://example.test/wheels/abc/kivy-1.whl", "a" * 64)
    assert "KIVY_WHEEL_URL=https://example.test/wheels/abc/kivy-1.whl\n" in text
    assert f"KIVY_WHEEL_SHA256={'a' * 64}\n" in text
    assert text == updater.render_lock("https://example.test/wheels/abc/kivy-1.whl", "a" * 64)


def test_update_lock_resolves_downloads_and_writes(updater, monkeypatch, tmp_path):
    """update_lock combines manifest entry and download checksum into lock file."""
    manifest = "https://example.test/wheels/wheels.json"
    wheel_path = "abc123/kivy-3.0.0.dev0-cp313-cp313-pyemscripten_2025_0_wasm32.whl"
    digest = "b" * 64
    monkeypatch.setattr(updater, "fetch_manifest", lambda url: ["ignored.whl", wheel_path])
    monkeypatch.setattr(updater, "download_sha256", lambda url: digest)
    lock_path = tmp_path / "kivy-wheel.lock"

    url, got_digest = updater.update_lock(manifest, lock_path)

    assert url == f"https://example.test/wheels/{wheel_path}"
    assert got_digest == digest
    assert lock_path.read_text(encoding="utf-8") == updater.render_lock(url, digest)


def test_committed_lock_has_url_and_sha256():
    """Checked-in lock pins both the wheel URL and its 64-char sha256."""
    lines = LOCK.read_text(encoding="utf-8").splitlines()
    values = dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))
    assert values["KIVY_WHEEL_URL"].startswith("https://")
    assert values["KIVY_WHEEL_URL"].endswith(".whl")
    assert len(values["KIVY_WHEEL_SHA256"]) == 64
    int(values["KIVY_WHEEL_SHA256"], 16)
