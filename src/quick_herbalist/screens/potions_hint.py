"""First-time potions screen hint overlay helpers."""

from quick_herbalist.game.hints import HINT_CLOSE_KEYS, HintBox, potions_hint_text

# Wider, taller box so the multi-line brewing instructions have room to wrap.
_HINT_BOX_W = 680
_HINT_BOX_H = 360


def show_potions_hint_if_due(screen, app):
    """Show the first-time potions hint on screen when due and mark it seen."""
    if not app.profile_manager.should_show_potions_hint():
        return None
    title, description = potions_hint_text()
    box = HintBox(
        app.sprite_manager,
        "hero_sprite",
        title,
        description,
        on_close=lambda: clear_potions_hint(screen),
        box_w=_HINT_BOX_W,
        box_h=_HINT_BOX_H,
        desc_font=17,
        desc_valign="top",
    )
    screen.add_widget(box)
    screen.potions_hint_box = box
    app.profile_manager.mark_potions_hint_seen()
    return box


def clear_potions_hint(screen):
    """Remove the potions hint overlay from screen when present."""
    box = getattr(screen, "potions_hint_box", None)
    if box is None:
        return
    screen.remove_widget(box)
    screen.potions_hint_box = None


def handle_potions_hint_key(screen, key):
    """Consume a key while the potions hint is open; close keys dismiss it."""
    if getattr(screen, "potions_hint_box", None) is None:
        return False
    if key in HINT_CLOSE_KEYS:
        clear_potions_hint(screen)
    return True
