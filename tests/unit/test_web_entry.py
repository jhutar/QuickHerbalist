"""Tests for the web (Emscripten/pyodide) profile store and entry point."""

import json
import sys
from unittest import mock

import pytest

from quick_herbalist import web_entry
from quick_herbalist.profile_store import ProfileStoreError
from quick_herbalist.profiles import ProfileManager


class _JsNull:
    """Stand-in for pyodide.ffi.JsNull (the localStorage null sentinel)."""


@pytest.fixture
def web_env(monkeypatch):
    """Install fake js/pyodide modules backed by an in-memory localStorage dict."""
    store = {}
    localStorage = mock.MagicMock()
    localStorage.getItem.side_effect = lambda key: store.get(key)
    localStorage.setItem.side_effect = lambda key, value: store.__setitem__(key, value)
    js_mod = mock.MagicMock(localStorage=localStorage)
    ffi_mod = mock.MagicMock(JsNull=_JsNull, to_js=lambda value: value)
    pyodide_mod = mock.MagicMock(ffi=ffi_mod)
    monkeypatch.setitem(sys.modules, "js", js_mod)
    monkeypatch.setitem(sys.modules, "pyodide", pyodide_mod)
    monkeypatch.setitem(sys.modules, "pyodide.ffi", ffi_mod)
    return store


def test_is_web_false_on_desktop():
    """is_web must report False outside Emscripten (this suite runs on desktop)."""
    if "emscripten" in sys.platform:  # pragma: no cover
        pytest.skip("running under Emscripten")
    assert web_entry.is_web() is False


def test_localstorage_store_missing_returns_none(web_env):
    """An empty localStorage reports no stored profile document."""
    assert web_entry.LocalStorageProfileStore().load() is None


def test_localstorage_store_roundtrip_persists_profile(web_env):
    """ProfileManager writes through the web store and a fresh manager reloads it."""
    store = web_entry.LocalStorageProfileStore()
    pm = ProfileManager(store)
    pm.create_character("WebHero")

    saved = json.loads(web_env[web_entry.LOCALSTORAGE_KEY])
    assert saved["active_character"] == "WebHero"

    pm2 = ProfileManager(store)
    assert pm2.active_character_name == "WebHero"


def test_localstorage_store_corrupt_json_raises(web_env):
    """Invalid JSON in localStorage is surfaced as ProfileStoreError."""
    web_env[web_entry.LOCALSTORAGE_KEY] = "{not json"

    with pytest.raises(ProfileStoreError):
        web_entry.LocalStorageProfileStore().load()


def test_localstorage_store_non_object_json_raises(web_env):
    """A JSON value that is not an object is rejected."""
    web_env[web_entry.LOCALSTORAGE_KEY] = "[]"

    with pytest.raises(ProfileStoreError):
        web_entry.LocalStorageProfileStore().load()


def test_main_wires_localstorage_store_into_app(monkeypatch):
    """web_entry.main builds the web store and passes it to QuickHerbalistApp."""
    captured = {}

    class FakeApp:
        """Capture the injected store and record run()."""

        def __init__(self, profile_store=None):
            """Remember the injected profile store."""
            captured["store"] = profile_store

        def run(self):
            """Mark that the app was started."""
            captured["ran"] = True

    fake_module = mock.MagicMock(QuickHerbalistApp=FakeApp)
    monkeypatch.setitem(sys.modules, "quick_herbalist.app", fake_module)

    web_entry.main()

    assert isinstance(captured["store"], web_entry.LocalStorageProfileStore)
    assert captured["ran"] is True
