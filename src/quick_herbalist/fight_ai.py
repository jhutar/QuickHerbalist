"""Basic computer opponent for fights: chase, strike, retreat, occasional block."""

import random

from quick_herbalist.fight import (
    FIGHT_MOVE_SPEED,
    FIGHT_STRIKE_COST,
    AIControls,
    rects_overlap,
)

BLOCK_CHANCE = 0.3
BLOCK_ROLL_INTERVAL = 0.5
BLOCK_HOLD_TIME = 0.5
RETREAT_DISTANCE = 60.0
RETREAT_DURATION = RETREAT_DISTANCE / FIGHT_MOVE_SPEED
VERTICAL_ALIGN_TOLERANCE = 4.0


class FightAI:
    """Deterministic-when-seeded enemy controller for one fight."""

    def __init__(self, rng=None):
        """Create the AI with an injectable random generator."""
        self._rng = rng if rng is not None else random.Random()
        self._last_enemy_hp = None
        self._retreat_timer = 0.0
        self._block_timer = 0.0
        self._block_roll_timer = 0.0

    def update(self, fight, dt):
        """Return this step's controls for the enemy fighter."""
        enemy = fight.enemy
        hero = fight.hero
        if fight.finished:
            return AIControls()
        self._track_damage(enemy.hp)
        self._tick_timers(dt)
        if enemy.hitstun > 0 or enemy.striking:
            return AIControls()
        self._retreat_timer = max(0.0, self._retreat_timer - dt)
        if self._retreat_timer > 0:
            return AIControls(move_x=1)
        if self._block_timer > 0:
            return AIControls(block=True)
        if self._try_start_block(enemy, hero):
            return AIControls(block=True)
        return self._chase_controls(enemy, hero)

    def _track_damage(self, enemy_hp):
        """Start a short retreat whenever the enemy lost health since last step."""
        if self._last_enemy_hp is None:
            self._last_enemy_hp = enemy_hp
            return
        if enemy_hp < self._last_enemy_hp:
            self._retreat_timer = RETREAT_DURATION
        self._last_enemy_hp = enemy_hp

    def _tick_timers(self, dt):
        """Count down block and block-roll timers."""
        self._block_timer = max(0.0, self._block_timer - dt)
        self._block_roll_timer = max(0.0, self._block_roll_timer - dt)

    def _try_start_block(self, enemy, hero):
        """Roll once per interval to block when the hero can reach the enemy."""
        if self._block_roll_timer > 0:
            return False
        self._block_roll_timer = BLOCK_ROLL_INTERVAL
        if not enemy.can_block:
            return False
        if not rects_overlap(hero.strike_rect(1), enemy.hitbox_rect):
            return False
        if self._rng.random() >= BLOCK_CHANCE:
            return False
        self._block_timer = BLOCK_HOLD_TIME
        return True

    def _chase_controls(self, enemy, hero):
        """Close in on the hero and attack when within reach and able."""
        enemy_rect = enemy.hitbox_rect
        hero_rect = hero.hitbox_rect
        horizontal_gap = enemy_rect[0] - (hero_rect[0] + hero_rect[2])
        move_x = -1 if horizontal_gap > enemy.reach else 0
        vertical_diff = hero.center[1] - enemy.center[1]
        if abs(vertical_diff) <= VERTICAL_ALIGN_TOLERANCE:
            move_y = 0
        else:
            move_y = 1 if vertical_diff > 0 else -1
        strike = (
            enemy.can_strike
            and enemy.stamina >= FIGHT_STRIKE_COST
            and rects_overlap(enemy.strike_rect(-1), hero_rect)
        )
        return AIControls(move_x=move_x, move_y=move_y, strike=strike)
