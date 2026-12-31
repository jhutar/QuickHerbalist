"""Greenhouse screen: place collected flowers in a decorative rectangle."""

import copy
import logging

from kivy.app import App
from kivy.uix.label import Label

from quick_herbalist.greenhouse import (
    FLOWER_SIZE,
    HALF_FLOWER,
    clamp_center,
    render_order,
    sanitize_placements,
)
from quick_herbalist.localization import _
from quick_herbalist.screens.base import KeyboardScreen, load_screen_kv
from quick_herbalist.screens.widgets import Draggable

logger = logging.getLogger(__name__)


class GreenhouseScreen(KeyboardScreen):
    """Screen for arranging collected flowers inside a fixed greenhouse area."""

    def on_pre_enter(self):
        """Load working copies of inventory and greenhouse state and render them."""
        app = App.get_running_app()
        self.ids.title.text = _("Greenhouse")
        self.ids.back_btn.text = _("Back to Game Menu")
        known_sprites = app.sprite_manager.names()
        raw_inventory = app.profile_manager.get_inventory()
        self._inventory = copy.deepcopy(raw_inventory) if isinstance(raw_inventory, dict) else {}
        raw_placements = app.profile_manager.get_greenhouse()
        self._placements = sanitize_placements(raw_placements, known_sprites)
        self._dirty = self._placements != raw_placements
        self._chips = {}
        self._empty_label = None
        self._flower_widgets = {}
        if not getattr(self, "_area_pos_bound", False):
            self.ids.greenhouse_area.bind(pos=self._on_greenhouse_area_moved)
            self._area_pos_bound = True
        self._render_inventory()
        self._render_greenhouse()

    def on_leave(self):
        """Commit the greenhouse state once when leaving, then release the keyboard."""
        if getattr(self, "_dirty", False):
            app = App.get_running_app()
            app.profile_manager.apply_greenhouse_state(self._inventory, self._placements)
            self._dirty = False
        super().on_leave()

    def _render_inventory(self):
        """Rebuild the vertical inventory strip from the working inventory copy."""
        strip = self.ids.inventory_strip
        strip.clear_widgets()
        self._chips = {}
        self._empty_label = None
        app = App.get_running_app()
        known_sprites = app.sprite_manager.names()
        for sprite_name in sorted(self._inventory):
            count = self._inventory[sprite_name]
            if count <= 0:
                continue
            if sprite_name not in known_sprites:
                logger.warning(
                    "Skipping unknown inventory sprite '%s' (legacy save data?)",
                    sprite_name,
                )
                continue
            self._add_chip(sprite_name, count)
        if not self._chips:
            self._show_empty_inventory()

    def _on_greenhouse_area_moved(self, *args):
        """Keep flower widgets aligned when the greenhouse rectangle moves."""
        self._sync_flower_widget_positions()

    def _sync_flower_widget_positions(self):
        """Place every flower widget at its stored local position plus area offset."""
        for placement in self._placements:
            widget = self._flower_widgets.get(id(placement))
            if widget is not None:
                self._position_flower_widget(widget, placement["x"], placement["y"])

    def _position_flower_widget(self, widget, x, y):
        """Move a flower widget and its sprite to a greenhouse-local center point."""
        area = self.ids.greenhouse_area
        widget.pos = (area.x + x - HALF_FLOWER, area.y + y - HALF_FLOWER)
        widget.flower_sprite.pos = widget.pos

    def _render_greenhouse(self):
        """Rebuild flower widgets inside the greenhouse in Y stacking order."""
        self.ids.greenhouse_area.clear_widgets()
        self._flower_widgets = {}
        for placement in self._placements:
            self._flower_widgets[id(placement)] = self._make_flower_widget(placement)
        for placement in render_order(self._placements):
            self.ids.greenhouse_area.add_widget(self._flower_widgets[id(placement)])

    def _add_chip(self, sprite_name, count):
        """Create one draggable inventory chip and add it to the strip."""
        if self._empty_label is not None:
            self.ids.inventory_strip.remove_widget(self._empty_label)
            self._empty_label = None
        chip, label = self._make_chip(sprite_name, count)
        self.ids.inventory_strip.add_widget(chip)
        self._chips[sprite_name] = {"widget": chip, "label": label}

    def _make_chip(self, sprite_name, count):
        """Build a draggable inventory chip plus the label that shows its count."""
        app = App.get_running_app()
        chip = Draggable(size_hint=(1, None), height=96)
        chip.size_hint = (1, None)
        chip.height = 96
        chip.drag_proxy_size = FLOWER_SIZE
        chip.drop_target = self.ids.greenhouse_area
        chip.drop_handler = lambda touch, s=sprite_name: self._on_inventory_dropped(s, touch)
        sprite = app.sprite_manager.get(sprite_name)
        sprite.size_hint = (None, None)
        sprite.size = (44, 44)
        sprite.pos_hint = {"center_x": 0.5, "top": 1.0}
        label = Label(
            text=f"{_(sprite_name)} ({count}x)",
            font_size=14,
            color=(1, 1, 1, 1),
            size_hint=(None, None),
            size=(120, 40),
        )
        label.pos_hint = {"x": 0.04, "y": 0.0}
        chip.add_widget(sprite)
        chip.add_widget(label)
        chip.drag_image_source = sprite.frames_data[0].path
        return chip, label

    def _show_empty_inventory(self):
        """Show the placeholder label when no flowers are available."""
        label = Label(text=_("No flowers"), font_size=16, color=(0.7, 0.7, 0.7, 1))
        label.pos_hint = {"x": 0.05, "center_y": 0.5}
        self._empty_label = label
        self.ids.inventory_strip.add_widget(label)

    def _sync_inventory_chip(self, sprite_name):
        """Update the inventory chip for one sprite after its count changed."""
        count = self._inventory.get(sprite_name, 0)
        entry = self._chips.get(sprite_name)
        if count <= 0:
            if entry is not None:
                self.ids.inventory_strip.remove_widget(entry["widget"])
                del self._chips[sprite_name]
                if not self._chips:
                    self._show_empty_inventory()
            return
        if entry is not None:
            entry["label"].text = f"{_(sprite_name)} ({count}x)"
            return
        self._add_chip(sprite_name, count)

    def _make_flower_widget(self, placement):
        """Build the draggable animated sprite for one placed flower."""
        app = App.get_running_app()
        x, y = placement["x"], placement["y"]
        widget = Draggable(size=(FLOWER_SIZE, FLOWER_SIZE))
        widget.size = (FLOWER_SIZE, FLOWER_SIZE)
        widget.size_hint = (None, None)
        widget.hide_on_drag = True
        widget.drag_proxy_size = FLOWER_SIZE
        widget.drop_target = self.ids.greenhouse_area
        widget.drop_handler = lambda touch, p=placement: self._on_flower_dropped(p, touch)
        widget.click_handler = lambda p=placement: self._remove_placement(p)
        widget.drag_end_handler = lambda touch, dropped, p=placement: self._on_flower_drag_end(
            p, touch, dropped
        )
        sprite = app.sprite_manager.get(placement["sprite"])
        sprite.size_hint = (None, None)
        sprite.size = (FLOWER_SIZE, FLOWER_SIZE)
        widget.flower_sprite = sprite
        widget.add_widget(sprite)
        widget.drag_image_source = sprite.frames_data[0].path
        self._position_flower_widget(widget, x, y)
        return widget

    def _local_drop_position(self, touch):
        """Return the touch point in greenhouse-local pixel coordinates."""
        area = self.ids.greenhouse_area
        return touch.x - area.x, touch.y - area.y

    def _on_inventory_dropped(self, sprite_name, touch):
        """Move one flower from the inventory into the greenhouse at the drop point."""
        if self._inventory.get(sprite_name, 0) <= 0:
            return
        x, y = clamp_center(*self._local_drop_position(touch))
        self._inventory[sprite_name] -= 1
        if self._inventory[sprite_name] <= 0:
            del self._inventory[sprite_name]
        self._sync_inventory_chip(sprite_name)
        placement = {"sprite": sprite_name, "x": x, "y": y}
        self._placements.append(placement)
        widget = self._make_flower_widget(placement)
        self._flower_widgets[id(placement)] = widget
        self._reorder_greenhouse()
        self._dirty = True

    def _on_flower_dropped(self, placement, touch):
        """Move a placed flower to the drop point, clamped inside the rectangle."""
        if not any(current is placement for current in self._placements):
            return
        x, y = clamp_center(*self._local_drop_position(touch))
        placement["x"] = x
        placement["y"] = y
        widget = self._flower_widgets.get(id(placement))
        if widget is not None:
            self._position_flower_widget(widget, x, y)
        self._reorder_greenhouse()
        self._dirty = True

    def _on_flower_drag_end(self, placement, touch, dropped):
        """Return a placed flower to the inventory when dropped outside."""
        if not dropped:
            self._remove_placement(placement)

    def _remove_placement(self, placement):
        """Remove one placed flower and return it to the inventory."""
        index = next(
            (i for i, current in enumerate(self._placements) if current is placement), None
        )
        if index is None:
            return
        removed = self._placements.pop(index)
        widget = self._flower_widgets.pop(id(removed), None)
        if widget is not None:
            self.ids.greenhouse_area.remove_widget(widget)
        sprite_name = removed["sprite"]
        self._inventory[sprite_name] = self._inventory.get(sprite_name, 0) + 1
        self._sync_inventory_chip(sprite_name)
        self._dirty = True

    def _reorder_greenhouse(self):
        """Re-add flower widgets back to front so lower Y flowers draw on top."""
        area = self.ids.greenhouse_area
        for placement in self._placements:
            widget = self._flower_widgets.get(id(placement))
            if widget is not None:
                area.remove_widget(widget)
        for placement in render_order(self._placements):
            widget = self._flower_widgets.get(id(placement))
            if widget is not None:
                area.add_widget(widget)

    def on_back(self):
        """Return to game menu hub when leaving the greenhouse screen."""
        self.manager.current = "game_menu"


load_screen_kv("greenhouse.kv")
