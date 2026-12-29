"""Kivy-free one-on-one fight rules: movement, stamina, strikes, blocks, outcome."""

import enum
import logging
from collections.abc import Callable
from dataclasses import dataclass

from quick_herbalist.potions import RUN_SLOT_COUNT
from quick_herbalist.run import SCREEN_H, SCREEN_W, rects_overlap, scaled_hitbox

logger = logging.getLogger(__name__)

# Base stats and progression; profile stores the same reach/power values.
FIGHT_BASE_REACH = 60.0
FIGHT_BASE_POWER = 10.0
FIGHT_REACH_STEP = 4.0
FIGHT_POWER_STEP = 2.0
FIGHT_MAX_REACH = 300.0
FIGHT_MAX_POWER = 60.0

# Combat tuning.
FIGHT_HP = 100.0
FIGHT_STAMINA_MAX = 100.0
FIGHT_STAMINA_REGEN_PER_SECOND = 10.0  # +1 every 100 ms
FIGHT_STRIKE_COST = 20.0
FIGHT_BLOCK_DRAIN_PER_SECOND = 30.0
FIGHT_BLOCK_MIN_STAMINA = 30.0
FIGHT_MOVE_SPEED = 220.0
FIGHT_STRIKE_DURATION = 0.25
FIGHT_STRIKE_HIT_TIME = 0.12
FIGHT_STRIKE_COOLDOWN = 0.45
FIGHT_BLOCK_DAMAGE_FACTOR = 0.25
FIGHT_HITSTUN = 0.15
FIGHT_KNOCKBACK = 8.0

# Starting arena placement: hero always stays left of the enemy.
HERO_START_X = 160.0
ENEMY_START_X = 560.0


class FightOutcome(enum.StrEnum):
    """Final result of a fight."""

    WON = "won"
    LOST = "lost"


@dataclass
class FightEvents:
    """One-shot events produced by one fight step."""

    hit_landed: bool = False
    hit_blocked: bool = False
    outcome: FightOutcome | None = None


class Fighter:
    """One combatant: position, hitbox, health, stamina, and action timers."""

    def __init__(self, name, x, y, size, geometry, reach, power):
        """Create a fighter at (x, y) with the scaled sprite hitbox and stats."""
        self.name = name
        self.x = float(x)
        self.y = float(y)
        self.size = size
        self._hitbox = scaled_hitbox(geometry, size)
        self.reach = float(reach)
        self.power = float(power)
        self.max_hp = FIGHT_HP
        self.hp = FIGHT_HP
        self.max_stamina = FIGHT_STAMINA_MAX
        self.stamina = FIGHT_STAMINA_MAX
        self.blocking = False
        self.hitstun = 0.0
        self.cooldown = 0.0
        self.strike_elapsed: float | None = None
        self.strike_hit = False

    @property
    def pos(self) -> tuple:
        """Return the fighter's (x, y) position."""
        return (self.x, self.y)

    @property
    def center(self) -> tuple:
        """Return the fighter's center point."""
        return (self.x + self.size[0] / 2, self.y + self.size[1] / 2)

    @property
    def hitbox_rect(self) -> tuple:
        """World-space collision box: position plus scaled sprite hitbox."""
        hx, hy, hw, hh = self._hitbox
        return (self.x + hx, self.y + hy, hw, hh)

    @property
    def striking(self) -> bool:
        """True while this fighter is mid-strike."""
        return self.strike_elapsed is not None

    @property
    def can_strike(self) -> bool:
        """True when a new strike may start right now."""
        return (
            not self.blocking
            and self.hitstun <= 0
            and not self.striking
            and self.cooldown <= 0
            and self.stamina >= FIGHT_STRIKE_COST
        )

    @property
    def can_block(self) -> bool:
        """True when blocking may start right now."""
        return not self.striking and self.hitstun <= 0 and self.stamina >= FIGHT_BLOCK_MIN_STAMINA

    def start_strike(self):
        """Consume stamina and start a strike animation at time zero."""
        self.stamina -= FIGHT_STRIKE_COST
        self.strike_elapsed = 0.0
        self.strike_hit = False
        self.cooldown = FIGHT_STRIKE_COOLDOWN

    def end_strike(self):
        """Stop the active strike, keeping any cooldown remaining."""
        self.strike_elapsed = None
        self.strike_hit = False

    def cancel_actions(self):
        """Interrupt an active strike and drop any block."""
        self.end_strike()
        self.blocking = False

    def knockback(self, distance, direction):
        """Move the fighter horizontally by distance in direction (+1 right, -1 left)."""
        self.x += distance * direction

    def tick(self, dt):
        """Advance cooldown and hitstun timers by dt seconds."""
        self.cooldown = max(0.0, self.cooldown - dt)
        self.hitstun = max(0.0, self.hitstun - dt)

    def update_stamina(self, dt, block_held):
        """Regenerate stamina and apply hold-block drain/entry/break rules."""
        self.stamina = min(self.max_stamina, self.stamina + FIGHT_STAMINA_REGEN_PER_SECOND * dt)
        if block_held and not self.blocking and self.can_block:
            self.blocking = True
        if not self.blocking:
            return
        if not block_held:
            self.blocking = False
            return
        self.stamina -= FIGHT_BLOCK_DRAIN_PER_SECOND * dt
        if self.stamina <= 0:
            self.stamina = 0.0
            self.blocking = False

    def take_hit(self, power, blocked, direction):
        """Apply damage and, for unblocked hits, hitstun and knockback."""
        if blocked:
            self.hp = max(0.0, self.hp - power * FIGHT_BLOCK_DAMAGE_FACTOR)
            return
        self.hp = max(0.0, self.hp - power)
        self.hitstun = FIGHT_HITSTUN
        self.cancel_actions()
        self.knockback(FIGHT_KNOCKBACK, direction)

    def strike_rect(self, facing):
        """Return the strike hit rectangle in front of the fighter."""
        x, y, w, h = self.hitbox_rect
        if facing > 0:
            return (x + w, y, self.reach, h)
        return (x - self.reach, y, self.reach, h)


# Registry for future fight potion effects: potion id -> factory(fight) -> effect.
FIGHT_EFFECT_FACTORIES: dict[str, Callable[["Fight"], object]] = {}


class Fight:
    """State and rules for one hero-vs-enemy fight."""

    def __init__(
        self,
        hero_geometry,
        enemy_geometry,
        hero_stats=None,
        loadout=None,
        ai=None,
    ):
        """Create a fight with hero stats/loadout, enemy geometry, and optional AI."""
        if hero_geometry is None or enemy_geometry is None:
            raise ValueError("fight needs sprite geometry for hero and enemy")
        stats = hero_stats or {}
        reach = stats.get("reach", FIGHT_BASE_REACH)
        power = stats.get("power", FIGHT_BASE_POWER)
        self.hero = Fighter(
            "hero",
            HERO_START_X,
            (SCREEN_H - 128) / 2,
            (128, 128),
            hero_geometry,
            reach,
            power,
        )
        self.enemy = Fighter(
            "enemy",
            ENEMY_START_X,
            (SCREEN_H - 64) / 2,
            (64, 64),
            enemy_geometry,
            FIGHT_BASE_REACH,
            FIGHT_BASE_POWER,
        )
        self.hero_loadout = self._initial_loadout(loadout)
        self.enemy_loadout = [None] * RUN_SLOT_COUNT
        self.ai = ai
        self.active_effects = []
        self._hero_move = {"up": False, "down": False, "left": False, "right": False}
        self._hero_strike_requested = False
        self._hero_block_held = False
        self._outcome: FightOutcome | None = None

    @staticmethod
    def _initial_loadout(loadout) -> list:
        """Return a RUN_SLOT_COUNT slot list copied from profile input."""
        slots = list(loadout) if loadout is not None else []
        slots = slots[:RUN_SLOT_COUNT]
        return slots + [None] * (RUN_SLOT_COUNT - len(slots))

    @property
    def outcome(self) -> FightOutcome | None:
        """Final fight outcome once resolved, else None."""
        return self._outcome

    @property
    def finished(self) -> bool:
        """True once the fight has a win or lose outcome."""
        return self._outcome is not None

    def set_move(self, direction, active):
        """Set or clear hero movement for 'up', 'down', 'left', or 'right'."""
        if direction not in self._hero_move:
            raise ValueError(f"direction must be up/down/left/right, got {direction!r}")
        self._hero_move[direction] = bool(active)

    def request_strike(self):
        """Request one hero strike on the next step; ignored once finished."""
        if not self.finished:
            self._hero_strike_requested = True

    def set_block(self, active):
        """Set hero hold-block input; ignored once finished."""
        if not self.finished:
            self._hero_block_held = bool(active)

    def use_slot(self, slot_index):
        """Use a fight potion from the hero loadout, returning (slot, potion id) or None."""
        if not 0 <= slot_index < len(self.hero_loadout):
            raise ValueError(f"slot_index out of range: {slot_index!r}")
        potion_id = self.hero_loadout[slot_index]
        if potion_id is None:
            return None
        factory = FIGHT_EFFECT_FACTORIES.get(potion_id)
        if factory is None:
            logger.warning(
                "No fight effect registered for potion '%s', slot not consumed", potion_id
            )
            return None
        self.hero_loadout[slot_index] = None
        effect = factory(self)
        if effect is not None:
            self.active_effects.append(effect)
        return (slot_index, potion_id)

    def step(self, dt):
        """Advance the fight by dt seconds and return one-shot events."""
        events = FightEvents()
        if self.finished:
            return events
        enemy_controls = self._enemy_controls(dt)
        self._tick_fighter(self.hero, dt, self._hero_block_held)
        self._tick_fighter(self.enemy, dt, enemy_controls.block)
        self._start_actions(enemy_controls)
        self._advance_strikes(dt)
        self._move_fighters(dt, enemy_controls)
        self._resolve_strikes(events)
        self._end_finished_strikes()
        self._clamp_arena()
        self._tick_effects(dt)
        self._check_outcome(events)
        return events

    def _enemy_controls(self, dt):
        """Get enemy controls from the AI controller, or a neutral input."""
        if self.ai is None:
            return _neutral_controls()
        return self.ai.update(self, dt)

    def _tick_fighter(self, fighter, dt, block_held):
        """Advance one fighter's timers and stamina for this step."""
        fighter.tick(dt)
        fighter.update_stamina(dt, block_held)

    def _start_actions(self, enemy_controls):
        """Consume pending strike requests and start strikes when allowed."""
        if self._hero_strike_requested:
            self._hero_strike_requested = False
            if self.hero.can_strike:
                self.hero.start_strike()
        if enemy_controls.strike and self.enemy.can_strike:
            self.enemy.start_strike()

    def _advance_strikes(self, dt):
        """Advance active strike timers."""
        for fighter in (self.hero, self.enemy):
            if fighter.striking:
                fighter.strike_elapsed += dt

    def _end_finished_strikes(self):
        """End strikes that played their full duration."""
        for fighter in (self.hero, self.enemy):
            if fighter.striking and fighter.strike_elapsed >= FIGHT_STRIKE_DURATION:
                fighter.end_strike()

    def _resolve_strikes(self, events):
        """Run the single hit check for each strike that reached its hit time."""
        for attacker, target, facing in (
            (self.hero, self.enemy, 1),
            (self.enemy, self.hero, -1),
        ):
            if not attacker.striking or attacker.strike_hit:
                continue
            if attacker.strike_elapsed < FIGHT_STRIKE_HIT_TIME:
                continue
            attacker.strike_hit = True
            hit = attacker.strike_rect(facing)
            if not rects_overlap(hit, target.hitbox_rect):
                continue
            blocked = target.blocking
            target.take_hit(attacker.power, blocked, facing)
            events.hit_landed = True
            events.hit_blocked = events.hit_blocked or blocked

    def _move_fighters(self, dt, enemy_controls):
        """Apply hero and AI movement, respecting locks and arena bounds."""
        direction_x = int(self._hero_move["right"]) - int(self._hero_move["left"])
        direction_y = int(self._hero_move["up"]) - int(self._hero_move["down"])
        self._move_one(self.hero, self.enemy, direction_x, direction_y, dt, hero_left=True)
        self._move_one(
            self.enemy,
            self.hero,
            enemy_controls.move_x,
            enemy_controls.move_y,
            dt,
            hero_left=False,
        )

    def _move_one(self, fighter, other, dx, dy, dt, hero_left):
        """Move one fighter when free, clamping to arena and x-order bounds."""
        if fighter.blocking or fighter.striking or fighter.hitstun > 0:
            return
        step = FIGHT_MOVE_SPEED * dt
        if hero_left:
            min_x = 0.0
            max_x = other.x - fighter.size[0]
        else:
            min_x = other.x + other.size[0]
            max_x = SCREEN_W - fighter.size[0]
        if max_x < min_x:
            max_x = min_x
        fighter.x = max(min_x, min(max_x, fighter.x + dx * step))
        fighter.y = max(0.0, min(SCREEN_H - fighter.size[1], fighter.y + dy * step))

    def _clamp_arena(self):
        """Keep fighters inside the screen and ensure hero stays left of enemy."""
        for fighter in (self.hero, self.enemy):
            fighter.x = max(0.0, min(SCREEN_W - fighter.size[0], fighter.x))
            fighter.y = max(0.0, min(SCREEN_H - fighter.size[1], fighter.y))
        limit = self.enemy.x - self.hero.size[0]
        if self.hero.x > limit:
            self.hero.x = max(0.0, limit)
            self.enemy.x = max(self.enemy.x, self.hero.x + self.hero.size[0])
        if self.enemy.x + self.enemy.size[0] > SCREEN_W:
            self.enemy.x = SCREEN_W - self.enemy.size[0]
            self.hero.x = min(self.hero.x, self.enemy.x - self.hero.size[0])

    def _tick_effects(self, dt):
        """Tick active fight potion effects and drop effects that finished."""
        for effect in self.active_effects:
            tick = getattr(effect, "tick", None)
            if tick is not None:
                tick(dt)
        self.active_effects = [
            effect for effect in self.active_effects if getattr(effect, "finished", False) is False
        ]

    def _check_outcome(self, events):
        """Resolve the fight once either fighter runs out of health."""
        if self.enemy.hp <= 0:
            self._outcome = FightOutcome.WON
        elif self.hero.hp <= 0:
            self._outcome = FightOutcome.LOST
        else:
            return
        events.outcome = self._outcome


@dataclass(frozen=True)
class AIControls:
    """One AI step's movement and action intent."""

    move_x: int = 0
    move_y: int = 0
    strike: bool = False
    block: bool = False


def _neutral_controls() -> AIControls:
    """Return neutral AI controls."""
    return AIControls()
