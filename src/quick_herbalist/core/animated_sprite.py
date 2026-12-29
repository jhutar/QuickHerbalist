from kivy.clock import Clock
from kivy.graphics import Color, Line, Rectangle
from kivy.uix.widget import Widget

from quick_herbalist import debug
from quick_herbalist.core.frame import Frame


class AnimationStateController:
    """
    A Kivy-free, pure Python animation state model.
    Manages active frame index, accumulated delta-time, frame-level durations,
    and frame transitions in isolation.
    """

    def __init__(self, frames_data: list[Frame] = None):
        """Initialize with optional Frame values and reset animation state."""
        self.frames_data = frames_data or []
        self.current_frame_index = 0
        self.current_time = 0.0  # in ms

    def set_frames(self, frames_data: list[Frame]):
        """Replace current Frame values and reset animation state."""
        self.frames_data = frames_data or []
        self.current_frame_index = 0
        self.current_time = 0.0

    def reset_time(self):
        """Reset accumulated time without changing the frame index."""
        self.current_time = 0.0

    def tick(self, dt: float) -> bool:
        """
        Advances animation time by dt (in seconds).
        Returns True if the active frame index changed, False otherwise.
        """
        if not self.frames_data:
            return False

        # Convert delta-time from seconds to milliseconds
        self.current_time += dt * 1000.0
        frame = self.frames_data[self.current_frame_index % len(self.frames_data)]
        duration = frame.duration_ms

        if self.current_time >= duration:
            self.current_time = 0.0
            self.current_frame_index = (self.current_frame_index + 1) % len(self.frames_data)
            return True

        return False


class AnimatedSprite(Widget):
    """Widget that renders an animated Sprite while attached to the widget tree."""

    def __init__(self, sprite_name, frames_data, hitbox=None, **kwargs):
        """Create widget with sprite name, resolved Frame values, and optional hitbox."""
        self._event = None
        self._tracked_ancestors = []
        self._debug_rect = None
        self._debug_hitbox_rect = None
        super().__init__(**kwargs)
        self.sprite_name = sprite_name
        self.frames_data = frames_data or []
        if not self.frames_data:
            raise ValueError(f"No frames for sprite '{sprite_name}'")
        self._hitbox = hitbox

        # Delegate clock-ticks and time progression to the AnimationStateController
        self.controller = AnimationStateController(self.frames_data)

        with self.canvas:
            Color(1, 1, 1, 1)
            self.rect = Rectangle(pos=self.pos, size=self.size)

        if debug.enabled:
            with self.canvas:
                Color(1, 0.5, 0, 1)
                self._debug_rect = Line(rectangle=(*self.pos, *self.size), width=1.5)
                if self._hitbox is not None:
                    Color(1, 0, 0, 1)
                    self._debug_hitbox_rect = Line(
                        rectangle=self._debug_hitbox_geometry(), width=1.5
                    )

        self.bind(pos=self.update_rect)
        self.bind(size=self.update_rect_size)
        self._load_frame(0)
        self._track_ancestors()
        self._sync_animation_state()

    def on_parent(self, instance, value):
        """Track the new ancestor chain and start or stop the Clock tick."""
        self._track_ancestors()
        self._sync_animation_state()

    def _on_ancestor_parent_changed(self, instance, value):
        """Refresh attachment whenever an ancestor changes its parent."""
        self._track_ancestors()
        self._sync_animation_state()

    def _track_ancestors(self):
        """Bind parent changes on every Widget ancestor to observe tree attachment."""
        for ancestor in self._tracked_ancestors:
            ancestor.unbind(parent=self._on_ancestor_parent_changed)
        tracked = []
        ancestor = self.parent
        while isinstance(ancestor, Widget):
            ancestor.bind(parent=self._on_ancestor_parent_changed)
            tracked.append(ancestor)
            ancestor = ancestor.parent
        self._tracked_ancestors = tracked

    def _sync_animation_state(self):
        """Run the Clock tick only while this Sprite is attached to a window."""
        attached = self.get_root_window() is not None
        if attached and self._event is None:
            self._event = Clock.schedule_interval(self.update, 0.01)
        elif not attached and self._event is not None:
            Clock.unschedule(self._event)
            self._event = None

    @property
    def current_frame_index(self):
        return self.controller.current_frame_index

    @property
    def current_time(self):
        return self.controller.current_time

    def update_rect(self, *args):
        """Keep the texture rectangle synced with widget position."""
        self.rect.pos = self.pos
        self._update_debug_rect()

    def update_rect_size(self, *args):
        """Keep the texture rectangle synced with widget size."""
        self.rect.size = self.size
        self._update_debug_rect()

    def _update_debug_rect(self):
        """Keep debug sprite and hitbox outlines synced with widget geometry."""
        if self._debug_rect is not None:
            self._debug_rect.rectangle = (*self.pos, *self.size)
        if self._debug_hitbox_rect is not None:
            self._debug_hitbox_rect.rectangle = self._debug_hitbox_geometry()

    def _debug_hitbox_geometry(self):
        """Return the scaled world-space hitbox rectangle for debug drawing."""
        region_w = self.frames_data[0].w
        region_h = self.frames_data[0].h
        x, y, w, h = self._hitbox
        scale_x = self.size[0] / region_w
        scale_y = self.size[1] / region_h
        return (
            self.pos[0] + x * scale_x,
            self.pos[1] + y * scale_y,
            w * scale_x,
            h * scale_y,
        )

    def _load_frame(self, index):
        """Load Frame texture region and update widget size."""
        frame = self.frames_data[index]
        # Widget size is owned by the caller; the texture stretches to fit it.
        self.rect.texture = frame.texture()
        self.rect.size = self.size

    def update(self, dt):
        """Clock callback that ticks the controller and reloads frame on change."""
        if self.controller.tick(dt):
            self._load_frame(self.controller.current_frame_index)
