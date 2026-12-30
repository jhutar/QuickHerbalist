"""Kivy-free run state: rules, entities, spawning, effects, hints and outcome.

One Run owns everything that happens during a single level play. The scene
and screen modules adapt a Run to Kivy: they render its state, forward
input into it, and apply the one-shot events its step calls return.
"""

import enum
import logging
import math
import random
from collections.abc import Callable
from dataclasses import dataclass, field

from quick_herbalist.potions import RUN_SLOT_COUNT

logger = logging.getLogger(__name__)

SCREEN_W = 800
SCREEN_H = 600
# Rates converted from the original 60 fps per-frame constants (0.001 and
# speed/10 per frame) to per-second rates, so behavior is identical at any fps.
SPEED_GROWTH_PER_SECOND = 0.06
DISTANCE_PER_SPEED_SECOND = 6.0
# Max random spawn retries before a spawn is skipped.
SPAWN_POSITION_RETRIES = 10
# Random per-spawn decay step (seconds) applied while an interval ramps
# down toward its level's floor.
RAMP_STEP = 0.05
# How many px an entity must be inside the right viewport edge before its
# first-seen tutorial hint fires.
HINT_TRIGGER_DEPTH = 100


def rects_overlap(a: tuple, b: tuple) -> bool:
    """Return True when two (x, y, w, h) rectangles overlap."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by


@dataclass(frozen=True)
class SpriteGeometry:
    """First-Frame region size and region-relative hitbox of a Sprite."""

    region_size: tuple[float, float]
    hitbox: tuple[float, float, float, float]


def scaled_hitbox(geometry: SpriteGeometry, widget_size: tuple) -> tuple:
    """Scale a Sprite's region-relative hitbox into widget-local coordinates.

    The widget stretches the Sprite's first region to widget_size, so the
    hitbox offsets and size scale by widget_size / region_size.
    """
    region_w, region_h = geometry.region_size
    hx, hy, hw, hh = geometry.hitbox
    scale_x = widget_size[0] / region_w
    scale_y = widget_size[1] / region_h
    return (hx * scale_x, hy * scale_y, hw * scale_x, hh * scale_y)


class SpawnPacer:
    """Current spawn interval for one entity type, with an optional ramp.

    Each next_delay() call returns the current interval and, when a ramp
    floor is set, shrinks it by a random 0..RAMP_STEP seconds toward the
    floor. A pacer without a floor yields a constant interval.
    """

    def __init__(self, interval, ramp_to=None):
        """Create a pacer; ramp_to None means the interval never changes."""
        self.interval = interval
        self.ramp_to = ramp_to

    def next_delay(self):
        """Return the current interval, then shrink it toward the floor if set."""
        delay = self.interval
        if self.ramp_to is not None:
            self.interval = max(
                self.interval - random.uniform(0.0, RAMP_STEP),
                self.ramp_to,
            )
        return delay


@dataclass(frozen=True)
class FrameState:
    """Per-step data entities use so they need no view or widget access."""

    game_speed: float  # world scroll distance for this step, in px
    frame_factor: float  # dt * 60, for fps-independent custom motion
    hero: "Hero"


class Hero:
    """Hero position, size and scaled hitbox for one Run."""

    SIZE = (128, 128)
    START_X = SCREEN_W // 8 - 64
    START_Y = SCREEN_H // 2 - 64

    def __init__(self, geometry: SpriteGeometry):
        """Create the hero at the fixed starting position with scaled hitbox."""
        self.size = self.SIZE
        self.x = self.START_X
        self.y = self.START_Y
        self._hitbox = scaled_hitbox(geometry, self.size)

    @property
    def pos(self) -> tuple:
        """Hero position as an (x, y) tuple."""
        return (self.x, self.y)

    @pos.setter
    def pos(self, value: tuple) -> None:
        """Set hero position from an (x, y) tuple."""
        self.x, self.y = value

    @property
    def center_y(self) -> float:
        """Vertical center of the hero."""
        return self.y + self.size[1] / 2

    @property
    def hitbox_rect(self) -> tuple:
        """World-space collision box: hero pos + the scaled sprite hitbox."""
        x, y, w, h = self._hitbox
        return (self.x + x, self.y + y, w, h)

    def move_by(self, dy: float) -> None:
        """Move the hero vertically within the playfield bounds."""
        new_y = self.y + dy
        if new_y < 0:
            new_y = 0
        elif new_y + self.size[1] > SCREEN_H:
            new_y = SCREEN_H - self.size[1]
        self.y = new_y


class RunEntity:
    """Kivy-free base for spawnable entities: size, spawn window and hooks.

    Subclass overrides:
      TYPE, SIZE, SPAWN_X_MIN, SPAWN_X_MAX   type name, size and spawn window
      random_spawn_y()                       vertical placement
      move(frame)                            per-step motion
      on_enter(run, frame, events)           one-shot overlap reaction
      hero_speed_factor()                    hero speed multiplier while overlapping
      MAGNETIC                               pulled toward the hero by magnetism
      BEHIND_HERO                            True to draw behind the hero
    """

    TYPE = None
    SIZE = (32, 32)
    SPAWN_X_MIN = 0
    SPAWN_X_MAX = 100
    MAGNETIC = False
    BEHIND_HERO = False
    FIGHTABLE = False

    def __init__(self, entity_id, sprite_name, x, y, geometry: SpriteGeometry):
        """Create one entity with a stable id and its scaled hitbox."""
        self.id = entity_id
        self.type = self.TYPE
        self.sprite_name = sprite_name
        self.x = x
        self.y = y
        self.size = self.SIZE
        self._hitbox = scaled_hitbox(geometry, self.size)
        self.overlapping = False
        self.hint_triggered = False
        self.done = False

    @property
    def pos(self) -> tuple:
        """Entity position as an (x, y) tuple."""
        return (self.x, self.y)

    @pos.setter
    def pos(self, value: tuple) -> None:
        """Set entity position from an (x, y) tuple."""
        self.x, self.y = value

    @property
    def center_y(self) -> float:
        """Vertical center of the entity."""
        return self.y + self.size[1] / 2

    @property
    def hitbox_rect(self) -> tuple:
        """World-space collision box: entity pos + the scaled sprite hitbox."""
        x, y, w, h = self._hitbox
        return (self.x + x, self.y + y, w, h)

    @property
    def is_offscreen(self) -> bool:
        """True once the entity has fully left the playfield."""
        return self.x + self.size[0] < 0

    @classmethod
    def random_spawn_y(cls) -> int:
        """Pick a random y for a spawn; override for fixed vertical placement."""
        return random.randint(0, SCREEN_H - cls.SIZE[1])

    def move(self, frame: FrameState) -> None:
        """Advance one step; default scrolls left with the world."""
        self.x -= frame.game_speed

    def on_enter(self, run: "Run", frame: FrameState, events: "RunEvents") -> None:
        """React once on overlap; fightable entities start a fight and despawn."""
        if self.FIGHTABLE:
            events.fight_started = FightDue(self.type, self.sprite_name)
            self.done = True

    def hero_speed_factor(self) -> float:
        """Multiplier on hero movement speed while overlapping; default: 1.0."""
        return 1.0


class Flower(RunEntity):
    """Flower collectible: scores, adds to harvest and despawns."""

    TYPE = "flower"
    SIZE = (64, 64)
    SPAWN_X_MIN = 50
    SPAWN_X_MAX = 200
    MAGNETIC = True

    def on_enter(self, run: "Run", frame: FrameState, events: "RunEvents") -> None:
        """Score the flower, add it to the harvest and despawn it."""
        run.record_collect(self.sprite_name)
        events.collected.append(self.sprite_name)
        self.done = True


class Stone(RunEntity):
    """Stone obstacle that ends the run on contact."""

    TYPE = "stone"
    SIZE = (64, 53)
    SPAWN_X_MIN = 100
    SPAWN_X_MAX = 300

    def on_enter(self, run: "Run", frame: FrameState, events: "RunEvents") -> None:
        """Damage the hero: end the run and despawn the stone."""
        run.damage()
        events.damaged = True
        self.done = True


class Rock(Stone):
    """Bigger stone (pillar-sized) that ends the run on contact."""

    TYPE = "rock"
    SIZE = (96, 128)


class Spider(RunEntity):
    """Crawling enemy: scrolls slower than the world and chases the hero."""

    TYPE = "spider"
    FIGHTABLE = True
    SIZE = (64, 64)
    SPAWN_X_MIN = 50
    SPAWN_X_MAX = 200
    CHASE_SPEED = 1.5  # px/frame at 60 fps; hero can outrun it
    SCROLL_FACTOR = 0.4  # scrolls at a share of the world speed

    def move(self, frame: FrameState) -> None:
        """Scroll with the world and steer vertically toward the hero."""
        self.x -= frame.game_speed * self.SCROLL_FACTOR
        dy = frame.hero.center_y - self.center_y
        step = self.CHASE_SPEED * frame.frame_factor
        self.y += max(-step, min(step, dy))


class Hill(RunEntity):
    """Safe mound the hero passes through; slows hero movement while inside."""

    TYPE = "hill"
    SIZE = (64, 32)
    SPAWN_X_MIN = 100
    SPAWN_X_MAX = 300
    SPEED_FACTOR = 0.5
    BEHIND_HERO = True

    def hero_speed_factor(self) -> float:
        """Halve the hero's movement speed while overlapping the hill."""
        return self.SPEED_FACTOR


@dataclass(frozen=True)
class EntityType:
    """One registered entity kind: type name, RunEntity class and hint content key."""

    name: str
    entity_cls: type[RunEntity]
    hint_key: str


# Single source of truth for entity types usable in levels.yaml.
ENTITY_REGISTRY: dict[str, EntityType] = {
    entry.name: entry
    for entry in (
        EntityType("flower", Flower, "entity_hint_flower"),
        EntityType("stone", Stone, "entity_hint_stone"),
        EntityType("rock", Rock, "entity_hint_rock"),
        EntityType("spider", Spider, "entity_hint_spider"),
        EntityType("hill", Hill, "entity_hint_hill"),
    )
}

# Backwards-compatible view: type name -> RunEntity class.
ENTITY_TYPES: dict[str, type[RunEntity]] = {
    name: entry.entity_cls for name, entry in ENTITY_REGISTRY.items()
}


def get_entity_type(type_name: str) -> EntityType:
    """Return the registry entry for type_name; raise ValueError when unknown."""
    entry = ENTITY_REGISTRY.get(type_name)
    if entry is None:
        raise ValueError(
            f"unknown entity type '{type_name}'; registered types: {sorted(ENTITY_REGISTRY)}"
        )
    return entry


class RunEffect:
    """Base class for a timed in-run potion effect; subclasses implement tick()."""

    def tick(self, frame_factor):
        """Advance the effect by one step (frame_factor = dt * 60)."""


class MagnetEffect(RunEffect):
    """Pull live magnetic entities toward the hero while within its radius."""

    RADIUS = 100.0
    MIN_SPEED = 3.0
    MAX_SPEED = 30.0

    def __init__(self, hero: Hero, entities: list[RunEntity]):
        """Bind the effect to the run hero and live entity list."""
        self.hero = hero
        self.entities = entities

    def tick(self, frame_factor: float) -> None:
        """Pull each magnetic entity within RADIUS toward the hero center."""
        px, py = self._hero_center()
        for entity in self.entities:
            if not entity.MAGNETIC:
                continue
            pull = self._pull(entity, px, py, frame_factor)
            if pull is not None:
                entity.pos = (entity.x + pull[0], entity.y + pull[1])

    def _hero_center(self) -> tuple:
        """Return the hero center (x, y)."""
        hx, hy = self.hero.pos
        hw, hh = self.hero.size
        return (hx + hw / 2, hy + hh / 2)

    def _pull(self, entity: RunEntity, px: float, py: float, frame_factor: float) -> tuple | None:
        """Return this step's pull vector for one entity, or None when unaffected."""
        ex, ey = entity.pos
        ew, eh = entity.size
        dx = px - (ex + ew / 2)
        dy = py - (ey + eh / 2)
        dist = math.hypot(dx, dy)
        if dist == 0 or dist > self.RADIUS:
            return None
        speed = self.MAX_SPEED - (self.MAX_SPEED - self.MIN_SPEED) * dist / self.RADIUS
        return (dx / dist * speed * frame_factor, dy / dist * speed * frame_factor)


@dataclass
class ActiveEffect:
    """One running potion effect: id, seconds left, and its tick object (or None)."""

    potion_id: str
    remaining: float
    effect: RunEffect | None


def _make_magnet(run: "Run") -> RunEffect:
    """Create the magnetism effect bound to the given Run."""
    return MagnetEffect(run.hero, run.entities)


# Registry: potion id -> factory(Run) -> RunEffect.
EFFECT_FACTORIES: dict[str, Callable[["Run"], RunEffect]] = {"potion_magnetism": _make_magnet}


class Outcome(enum.StrEnum):
    """Final result of a Run."""

    WON = "won"
    LOST = "lost"


@dataclass(frozen=True)
class RunOutcome:
    """Immutable final result handed to the screen flow."""

    result: Outcome
    score: int
    distance: float
    harvest: dict[str, int]


@dataclass(frozen=True)
class HintDue:
    """One tutorial hint that should be shown for an entity type."""

    entity_type: str
    sprite_name: str


@dataclass(frozen=True)
class FightDue:
    """One fight triggered by colliding with a fightable run entity."""

    entity_type: str
    sprite_name: str


@dataclass
class RunEvents:
    """One-shot events and profile effects produced by one Run call."""

    collected: list[str] = field(default_factory=list)
    damaged: bool = False
    hints_triggered: list[HintDue] = field(default_factory=list)
    hint_shown: HintDue | None = None
    slot_used: tuple[int, str] | None = None
    fight_started: FightDue | None = None
    outcome: RunOutcome | None = None


@dataclass
class EntitySpec:
    """One spawnable entity type of a level: class, sprite, pacing, geometry."""

    entity_cls: type[RunEntity]
    sprite: str
    pacer: SpawnPacer = field(repr=False)
    geometry: SpriteGeometry = field(repr=False)
    remaining: float = 0.0


class Run:
    """State and rules for one play of a level, independent of any Kivy widget."""

    def __init__(
        self,
        level,
        recipes=None,
        loadout=None,
        hints_enabled=True,
        seen_entities=(),
        geometry=None,
    ):
        """Create a fresh run from a level, recipes, profile inputs and geometry."""
        self.level = level
        self.recipes = list(recipes or [])
        self._loadout = self._initial_loadout(loadout)
        self.hints_enabled = bool(hints_enabled)
        self._seen = set(seen_entities or ())
        self._geometry = dict(geometry or {})
        self.win_distance = level.distance
        self.max_speed = level.max_speed
        self.game_speed = level.start_speed
        self.distance = 0.0
        self.score = 0
        self.harvest: dict[str, int] = {}
        self.dead = False
        self._next_entity_id = 1
        self.entities: list[RunEntity] = []
        self.hero = Hero(self._geometry_for("hero_sprite"))
        self.moving_up = False
        self.moving_down = False
        self.touch_active = False
        self.target_y = 0.0
        self.active_effects: list[ActiveEffect] = []
        self._hint_queue: list[HintDue] = []
        self.active_hint: HintDue | None = None
        self._outcome: RunOutcome | None = None
        self._specs = self._build_specs()

    @staticmethod
    def _initial_loadout(loadout) -> list:
        """Return a RUN_SLOT_COUNT list of potion ids or None from profile input."""
        slots = list(loadout) if loadout is not None else []
        slots = slots[:RUN_SLOT_COUNT]
        return slots + [None] * (RUN_SLOT_COUNT - len(slots))

    def _geometry_for(self, sprite_name: str) -> SpriteGeometry:
        """Return the Sprite geometry passed at construction; fail fast if missing."""
        if sprite_name not in self._geometry:
            raise ValueError(f"missing sprite geometry for '{sprite_name}'")
        return self._geometry[sprite_name]

    def _build_specs(self) -> list[EntitySpec]:
        """Resolve level entity definitions into spawn specs with initial delays."""
        specs = []
        for definition in self.level.entities:
            entity_type = get_entity_type(definition.type)
            pacer = SpawnPacer(definition.interval, definition.ramp_to)
            specs.append(
                EntitySpec(
                    entity_cls=entity_type.entity_cls,
                    sprite=definition.sprite,
                    pacer=pacer,
                    geometry=self._geometry_for(definition.sprite),
                    remaining=pacer.next_delay(),
                )
            )
        return specs

    @property
    def outcome(self) -> RunOutcome | None:
        """Final outcome once the run ended, else None."""
        return self._outcome

    @property
    def finished(self) -> bool:
        """True once the run has a win or lose outcome."""
        return self._outcome is not None

    @property
    def hint_active(self) -> bool:
        """True while a tutorial hint pauses the run."""
        return self.active_hint is not None

    @property
    def hint_queue(self) -> list[HintDue]:
        """Queued hints waiting behind the active hint."""
        return list(self._hint_queue)

    def recipe_for(self, potion_id: str):
        """Return the Recipe with the given id, or None when unknown."""
        return next((recipe for recipe in self.recipes if recipe.id == potion_id), None)

    @property
    def loadout(self) -> list:
        """Return a copy of the remaining potion loadout slots."""
        return list(self._loadout)

    def clear_loadout_slot(self, slot_index: int) -> None:
        """Clear one loadout slot after a fight consumed its potion."""
        if not 0 <= slot_index < len(self._loadout):
            raise ValueError(f"slot_index out of range: {slot_index!r}")
        self._loadout[slot_index] = None

    def record_collect(self, sprite_name: str) -> None:
        """Score one collected entity and add it to the harvest."""
        self.score += 1
        self.harvest[sprite_name] = self.harvest.get(sprite_name, 0) + 1

    def damage(self) -> None:
        """Mark the run lost after a damaging hit."""
        self.dead = True

    def set_move(self, direction: str, active: bool) -> None:
        """Set or clear keyboard movement for 'up' or 'down'; pressing is ignored while paused."""
        if direction not in ("up", "down"):
            raise ValueError(f"direction must be 'up' or 'down', got {direction!r}")
        if active and (self.hint_active or self.finished):
            return
        if direction == "up":
            self.moving_up = active
        else:
            self.moving_down = active

    def start_touch(self, y: float) -> None:
        """Start touch movement toward y; ignored while paused or finished."""
        if self.hint_active or self.finished:
            return
        self.touch_active = True
        self.target_y = y

    def move_touch(self, y: float) -> None:
        """Update the touch movement target while a touch is active."""
        if self.touch_active and not self.hint_active and not self.finished:
            self.target_y = y

    def end_touch(self) -> None:
        """End touch movement."""
        self.touch_active = False

    def use_slot(self, slot_index: int) -> RunEvents:
        """Use the potion in a loadout slot, returning any profile/effect events."""
        events = RunEvents()
        if self.hint_active or self.finished:
            return events
        if not 0 <= slot_index < len(self._loadout):
            raise ValueError(f"slot_index out of range: {slot_index!r}")
        potion_id = self._loadout[slot_index]
        if potion_id is None:
            return events
        recipe = self.recipe_for(potion_id)
        if recipe is None:
            logger.warning("No recipe found for potion '%s', effect skipped", potion_id)
            return events
        factory = EFFECT_FACTORIES.get(potion_id)
        if factory is None:
            logger.warning("No effect registered for potion '%s', no in-run effect", potion_id)
        self._loadout[slot_index] = None
        events.slot_used = (slot_index, potion_id)
        self.active_effects.append(
            ActiveEffect(
                potion_id=potion_id,
                remaining=recipe.duration_seconds,
                effect=factory(self) if factory is not None else None,
            )
        )
        return events

    def dismiss_hint(self) -> RunEvents:
        """Dismiss the active hint; open the next queued one or resume the run."""
        events = RunEvents()
        if self.active_hint is None:
            return events
        self.active_hint = None
        self._open_next_hint(events)
        return events

    def close_hints(self) -> None:
        """Drop the active hint and its queue without producing events."""
        self.active_hint = None
        self._hint_queue = []

    def step(self, dt: float) -> RunEvents:
        """Advance the run by dt seconds and return one-shot events/outcome."""
        events = RunEvents()
        if self.finished or self.hint_active:
            return events
        if self._advance_rules(dt):
            self._finish(Outcome.WON, events)
            return events
        frame_factor = dt * 60.0
        frame = FrameState(self.game_speed * frame_factor, frame_factor, self.hero)
        self._step_entities(frame, events)
        if self.dead:
            self._finish(Outcome.LOST, events)
            return events
        self._check_hints(events)
        self._move_hero(frame_factor)
        self._step_effects(dt, frame_factor)
        if not self.hint_active:
            self._step_spawns(dt)
        return events

    def _advance_rules(self, dt: float) -> bool:
        """Advance speed and distance; return True once the win distance is reached."""
        self.game_speed = min(self.game_speed + SPEED_GROWTH_PER_SECOND * dt, self.max_speed)
        self.distance += self.game_speed * DISTANCE_PER_SPEED_SECOND * dt
        return self.distance >= self.win_distance

    def _finish(self, result: Outcome, events: RunEvents) -> None:
        """Record the immutable outcome and attach it to the events."""
        self._outcome = RunOutcome(
            result=result,
            score=self.score,
            distance=self.distance,
            harvest=dict(self.harvest),
        )
        events.outcome = self._outcome

    def _step_entities(self, frame: FrameState, events: RunEvents) -> None:
        """Move all live entities, resolve overlaps, and cull finished ones."""
        for entity in list(self.entities):
            entity.move(frame)
            now = rects_overlap(self.hero.hitbox_rect, entity.hitbox_rect)
            if now and not entity.overlapping:
                entity.on_enter(self, frame, events)
            entity.overlapping = now
            if entity.done or entity.is_offscreen:
                self.entities.remove(entity)

    def _check_hints(self, events: RunEvents) -> None:
        """Queue hints for unseen entity types crossing the trigger line."""
        if not self.hints_enabled:
            return
        for entity in self.entities:
            if entity.hint_triggered or entity.x > SCREEN_W - HINT_TRIGGER_DEPTH:
                continue
            entity.hint_triggered = True
            if entity.type in self._seen:
                continue
            self._seen.add(entity.type)
            hint = HintDue(entity.type, entity.sprite_name)
            self._hint_queue.append(hint)
            events.hints_triggered.append(hint)
        self._open_next_hint(events)

    def _open_next_hint(self, events: RunEvents) -> None:
        """Pop and activate the next queued hint when none is active."""
        if self.active_hint is not None or not self._hint_queue:
            return
        self.active_hint = self._hint_queue.pop(0)
        events.hint_shown = self.active_hint

    def _move_hero(self, frame_factor: float) -> None:
        """Move the hero from keyboard state or touch target, slowed by overlaps."""
        factor = min(
            (entity.hero_speed_factor() for entity in self.entities if entity.overlapping),
            default=1.0,
        )
        step = 6.0 * frame_factor * factor
        if self.touch_active:
            self._move_hero_to_touch(step)
        elif self.moving_up:
            self.hero.move_by(step)
        elif self.moving_down:
            self.hero.move_by(-step)

    def _move_hero_to_touch(self, step: float) -> None:
        """Move the hero toward the active touch target, stopping within 2 px."""
        diff_y = self.target_y - self.hero.center_y
        if abs(diff_y) <= 2:
            return
        if diff_y > 0:
            self.hero.move_by(min(step, diff_y))
        else:
            self.hero.move_by(-min(step, abs(diff_y)))

    def _step_effects(self, dt: float, frame_factor: float) -> None:
        """Count down active effects, tick live handlers, and drop expired ones."""
        for effect in self.active_effects:
            effect.remaining -= dt
        self.active_effects = [effect for effect in self.active_effects if effect.remaining > 0]
        for effect in self.active_effects:
            if effect.effect is not None:
                effect.effect.tick(frame_factor)

    def _step_spawns(self, dt: float) -> None:
        """Count down spawn timers and spawn every spec that comes due."""
        for spec in self._specs:
            spec.remaining -= dt
            if spec.remaining > 0:
                continue
            self._spawn(spec)
            spec.remaining = spec.pacer.next_delay()

    def _spawn(self, spec: EntitySpec) -> None:
        """Spawn one entity at a free position, or log and skip when none is free."""
        position = self._spawn_position(spec.entity_cls)
        if position is None:
            logger.warning(
                "No free spawn position for %s, skipping spawn", spec.entity_cls.__name__
            )
            return
        entity = spec.entity_cls(
            self._next_entity_id, spec.sprite, position[0], position[1], spec.geometry
        )
        self._next_entity_id += 1
        self.entities.append(entity)

    def _spawn_position(self, entity_cls: type[RunEntity]) -> tuple | None:
        """Pick a random spawn position that does not overlap live entities."""
        for _attempt in range(SPAWN_POSITION_RETRIES):
            x = SCREEN_W + random.randint(entity_cls.SPAWN_X_MIN, entity_cls.SPAWN_X_MAX)
            y = entity_cls.random_spawn_y()
            candidate = (x, y, entity_cls.SIZE[0], entity_cls.SIZE[1])
            if not any(rects_overlap(candidate, entity.hitbox_rect) for entity in self.entities):
                return x, y
        return None
