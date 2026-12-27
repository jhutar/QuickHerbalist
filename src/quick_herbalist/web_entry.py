"""Web (Emscripten/pyodide) entry point for QuickHerbalist.

Imported only by the web bundle loader (web/main.js); the desktop entry
point remains quick_herbalist.app.main(). This module owns the browser-only
localStorage profile store and passes it to the app composition root, so
browser logic never reaches desktop code.
"""

import json
import sys

from quick_herbalist.profile_store import ProfileStoreError

LOCALSTORAGE_KEY = "quick_herbalist_save"


def is_web() -> bool:
    """Return True when running under Emscripten (pyodide)."""
    return "emscripten" in sys.platform


class LocalStorageProfileStore:
    """Web profile store persisting the profile document as JSON in localStorage."""

    def __init__(self, key: str = LOCALSTORAGE_KEY):
        """Store the profile document under the given localStorage key."""
        self.key = key

    def load(self) -> dict | None:
        """Load the profile document; None when absent, fail fast when invalid."""
        from js import localStorage
        from pyodide.ffi import JsNull

        raw = localStorage.getItem(self.key)
        if raw is None or isinstance(raw, JsNull):
            return None
        try:
            data = json.loads(str(raw))
        except json.JSONDecodeError as e:
            raise ProfileStoreError(f"Invalid profile JSON in localStorage: {e}") from e
        if not isinstance(data, dict):
            raise ProfileStoreError("Stored profile document must be a JSON object")
        return data

    def save(self, document: dict) -> None:
        """Persist the profile document as JSON in localStorage."""
        from js import localStorage
        from pyodide.ffi import to_js

        localStorage.setItem(self.key, to_js(json.dumps(document)))


def main() -> None:
    """Run the game in the browser with a localStorage-backed profile store."""
    from quick_herbalist.app import QuickHerbalistApp

    QuickHerbalistApp(profile_store=LocalStorageProfileStore()).run()
