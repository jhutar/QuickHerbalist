"""First-time gym/fight hint overlay helpers shared by screen adapters."""

from quick_herbalist.game.hints import HINT_CLOSE_KEYS, HintBox, fight_hint_text


def show_fight_hint_if_due(screen, app):
    """Show the first-time fight hint on screen when due and mark it seen."""
    if not app.profile_manager.should_show_fight_hint():
        return None
    title, description = fight_hint_text()
    box = HintBox(
        app.sprite_manager,
        "hero_sprite",
        title,
        description,
        on_close=lambda: clear_fight_hint(screen),
    )
    screen.add_widget(box)
    screen.fight_hint_box = box
    app.profile_manager.mark_fight_hint_seen()
    return box


def clear_fight_hint(screen):
    """Remove the fight hint overlay from screen when present."""
    box = getattr(screen, "fight_hint_box", None)
    if box is None:
        return
    screen.remove_widget(box)
    screen.fight_hint_box = None


def handle_fight_hint_key(screen, key):
    """Consume a key while the fight hint is open; close keys dismiss it."""
    if getattr(screen, "fight_hint_box", None) is None:
        return False
    if key in HINT_CLOSE_KEYS:
        clear_fight_hint(screen)
    return True
