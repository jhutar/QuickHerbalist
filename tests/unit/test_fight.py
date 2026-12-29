"""Unit tests for Kivy-free fight rules: movement, stamina, strikes, outcome."""

import pytest

from quick_herbalist.fight import (
    FIGHT_BLOCK_DAMAGE_FACTOR,
    FIGHT_BLOCK_MIN_STAMINA,
    FIGHT_EFFECT_FACTORIES,
    FIGHT_HP,
    FIGHT_KNOCKBACK,
    FIGHT_POWER_STEP,
    FIGHT_REACH_STEP,
    FIGHT_STRIKE_COST,
    FIGHT_STRIKE_HIT_TIME,
    Fight,
    FightOutcome,
)
from quick_herbalist.run import SpriteGeometry

HERO_GEOMETRY = SpriteGeometry(region_size=(128, 128), hitbox=(17, 0, 93, 128))
SPIDER_GEOMETRY = SpriteGeometry(region_size=(64, 64), hitbox=(9.5, 7.2, 44, 49.6))


def _fight(stats=None, loadout=None, ai=None):
    """Create a fight with the real hero/spider hitbox geometry."""
    return Fight(
        hero_geometry=HERO_GEOMETRY,
        enemy_geometry=SPIDER_GEOMETRY,
        hero_stats=stats,
        loadout=loadout,
        ai=ai,
    )


def _place_in_reach(fight):
    """Move both fighters so the hero can strike the spider."""
    fight.hero.x = 100.0
    fight.hero.y = 236.0
    fight.enemy.x = 250.0
    fight.enemy.y = 268.0


class _FixedAI:
    """AI test double returning fixed controls every step."""

    def __init__(self, controls=None):
        """Store the controls this double returns."""
        from quick_herbalist.fight import AIControls

        self.controls = controls if controls is not None else AIControls()

    def update(self, fight, dt):
        """Return the fixed controls."""
        return self.controls


class _BlockAI(_FixedAI):
    """AI test double that always holds block."""

    def __init__(self):
        """Always request a block."""
        from quick_herbalist.fight import AIControls

        super().__init__(AIControls(block=True))


class _StrikeAI(_FixedAI):
    """AI test double that always requests a strike."""

    def __init__(self):
        """Always request a strike."""
        from quick_herbalist.fight import AIControls

        super().__init__(AIControls(strike=True))


def test_fight_initial_state_has_full_health_and_hero_left_of_enemy():
    """A new fight starts with full resources and hero left of the enemy."""
    fight = _fight(stats={"reach": 64, "power": 12})
    assert fight.hero.hp == FIGHT_HP
    assert fight.enemy.hp == FIGHT_HP
    assert fight.hero.stamina == 100.0
    assert fight.hero.reach == 64.0
    assert fight.hero.power == 12.0
    assert fight.enemy.reach == 60.0
    assert fight.hero.x + fight.hero.size[0] <= fight.enemy.x
    assert fight.outcome is None
    assert fight.finished is False


def test_hero_and_enemy_cannot_pass_or_overlap():
    """Moving toward each other clamps touching sprites and keeps hero left."""
    fight = _fight()
    fight.set_move("right", True)
    for _ in range(200):
        fight.step(1.0 / 60)
    assert fight.hero.x + fight.hero.size[0] == pytest.approx(fight.enemy.x)
    fight.set_move("right", False)
    for _ in range(200):
        fight.step(1.0 / 60)
    assert fight.hero.x + fight.hero.size[0] <= fight.enemy.x + 1e-9
    assert fight.hero.x >= 0.0
    assert fight.enemy.x + fight.enemy.size[0] <= 800.0


def test_enemy_moves_left_toward_hero_but_stops_at_contact():
    """Enemy movement is bounded by the hero's right edge."""
    fight = _fight()
    fight.hero.x = 300.0
    fight.enemy.x = 560.0
    fight.ai = _FixedAI()
    fight.ai.controls = _make_controls(move_x=-1)
    for _ in range(300):
        fight.step(1.0 / 60)
    assert fight.enemy.x == pytest.approx(fight.hero.x + fight.hero.size[0])


def _make_controls(**kwargs):
    """Build AIControls from keyword values for AI test doubles."""
    from quick_herbalist.fight import AIControls

    return AIControls(**kwargs)


def test_vertical_movement_is_clamped_to_screen():
    """Fighters cannot leave the 600px playfield vertically."""
    fight = _fight()
    fight.set_move("up", True)
    for _ in range(300):
        fight.step(1.0 / 60)
    assert fight.hero.y == pytest.approx(600 - fight.hero.size[1])
    fight.set_move("up", False)
    fight.set_move("down", True)
    for _ in range(500):
        fight.step(1.0 / 60)
    assert fight.hero.y == pytest.approx(0.0)


def test_stamina_regenerates_one_point_per_100ms():
    """Stamina regen is +1 per 100 ms up to the maximum."""
    fight = _fight()
    fight.hero.stamina = 50.0
    fight.step(0.1)
    assert fight.hero.stamina == pytest.approx(51.0)
    fight.hero.stamina = 99.5
    fight.step(0.1)
    assert fight.hero.stamina == pytest.approx(100.0)


def test_strike_costs_stamina_and_hits_once_at_hit_time():
    """A strike spends stamina, hits at 0.12s, and damages/knocks back once."""
    fight = _fight()
    _place_in_reach(fight)
    start_x = fight.enemy.x
    fight.request_strike()
    fight.step(0.0)
    assert fight.hero.striking is True
    assert fight.hero.stamina == pytest.approx(100.0 - FIGHT_STRIKE_COST)
    events = fight.step(FIGHT_STRIKE_HIT_TIME)
    assert events.hit_landed is True
    assert events.hit_blocked is False
    assert fight.enemy.hp == pytest.approx(100.0 - 10.0)
    assert fight.enemy.hitstun > 0
    assert fight.enemy.x > start_x
    assert fight.enemy.x - start_x == pytest.approx(FIGHT_KNOCKBACK)
    events2 = fight.step(0.01)
    assert events2.hit_landed is False
    assert fight.enemy.hp == pytest.approx(90.0)


def test_strike_requires_enough_stamina():
    """A strike request with less than 20 stamina does nothing."""
    fight = _fight()
    fight.hero.stamina = 10.0
    fight.request_strike()
    fight.step(0.0)
    assert fight.hero.striking is False
    assert fight.hero.stamina == pytest.approx(10.0)


def test_strike_cooldown_blocks_immediate_restrike():
    """Cooldown prevents starting another strike right after the animation."""
    fight = _fight()
    _place_in_reach(fight)
    fight.request_strike()
    fight.step(0.0)
    fight.step(0.25)
    assert fight.hero.striking is False
    assert fight.hero.cooldown > 0
    fight.request_strike()
    fight.step(0.0)
    assert fight.hero.striking is False
    fight.step(0.25)
    fight.request_strike()
    fight.step(0.0)
    assert fight.hero.striking is True


def test_block_reduces_damage_without_stun_or_knockback():
    """Blocked hits deal 25% damage and do not stun or knock back."""
    fight = _fight(ai=_BlockAI())
    _place_in_reach(fight)
    fight.step(0.0)
    assert fight.enemy.blocking is True
    start_x = fight.enemy.x
    fight.request_strike()
    fight.step(0.0)
    events = fight.step(FIGHT_STRIKE_HIT_TIME)
    assert events.hit_landed is True
    assert events.hit_blocked is True
    assert fight.enemy.hp == pytest.approx(100.0 - 10.0 * FIGHT_BLOCK_DAMAGE_FACTOR)
    assert fight.enemy.hitstun == 0.0
    assert fight.enemy.x == pytest.approx(start_x)


def test_block_cannot_start_below_minimum_stamina():
    """Blocking needs at least 30 stamina to start."""
    fight = _fight(ai=_BlockAI())
    fight.enemy.stamina = FIGHT_BLOCK_MIN_STAMINA - 1.0
    fight.step(0.0)
    assert fight.enemy.blocking is False


def test_hold_block_drains_stamina_and_breaks_at_zero():
    """Holding block drains 30/s (minus regen) and breaks when stamina hits 0."""
    fight = _fight()
    fight.set_block(True)
    fight.step(0.0)
    assert fight.hero.blocking is True
    fight.step(1.0)
    assert fight.hero.stamina == pytest.approx(70.0)
    for _ in range(4):
        fight.step(1.0)
    assert fight.hero.blocking is False
    assert fight.hero.stamina == pytest.approx(0.0)


def test_blocking_prevents_move_strike_and_ignores_held_strike():
    """While blocking the hero cannot move or start a strike."""
    fight = _fight()
    fight.set_block(True)
    fight.set_move("right", True)
    fight.request_strike()
    start_x = fight.hero.x
    fight.step(0.05)
    assert fight.hero.blocking is True
    assert fight.hero.striking is False
    assert fight.hero.x == pytest.approx(start_x)


def test_hitstun_prevents_actions():
    """Hitstun locks out movement and strikes for its duration."""
    fight = _fight(ai=_FixedAI(_make_controls(move_x=-1)))
    fight.hero.hitstun = 0.15
    fight.request_strike()
    fight.set_move("right", True)
    start_x = fight.hero.x
    fight.step(0.05)
    assert fight.hero.striking is False
    assert fight.hero.x == pytest.approx(start_x)
    fight.hero.hitstun = 0.0
    fight.request_strike()
    fight.set_block(False)
    fight.step(0.05)
    assert fight.hero.striking is True


def test_enemy_win_condition_only_when_hero_health_reaches_zero():
    """Hero loses only when hero HP hits 0; enemy dies gives hero the win."""
    fight = _fight(ai=_StrikeAI())
    _place_in_reach(fight)
    fight.hero.hp = 5.0
    fight.step(0.0)
    assert fight.enemy.striking is True
    events = fight.step(FIGHT_STRIKE_HIT_TIME)
    assert fight.hero.hp == 0.0
    assert fight.outcome == FightOutcome.LOST
    assert events.outcome == FightOutcome.LOST
    assert fight.finished is True

    won = _fight()
    _place_in_reach(won)
    won.enemy.hp = 5.0
    won.request_strike()
    won.step(0.0)
    events = won.step(FIGHT_STRIKE_HIT_TIME)
    assert won.enemy.hp == 0.0
    assert won.outcome == FightOutcome.WON
    assert events.outcome == FightOutcome.WON


def test_finished_fight_ignores_further_steps():
    """A finished fight produces no more movement or strike events."""
    fight = _fight()
    fight.enemy.hp = 0.0
    events = fight.step(0.0)
    assert events.outcome == FightOutcome.WON
    x = fight.hero.x
    fight.request_strike()
    fight.set_move("right", True)
    fight.step(0.5)
    assert fight.hero.x == pytest.approx(x)
    assert fight.hero.striking is False


def test_fight_potion_seam_does_nothing_without_registered_effect():
    """An unregistered potion is not consumed and produces no effect."""
    fight = _fight(loadout=["potion_magnetism", None, None])
    assert fight.use_slot(0) is None
    assert fight.hero_loadout == ["potion_magnetism", None, None]
    assert fight.use_slot(1) is None
    with pytest.raises(ValueError):
        fight.use_slot(3)


def test_fight_potion_seam_consumes_slot_and_ticks_effect(monkeypatch):
    """A registered fight potion consumes its slot and its effect is ticked."""

    class _Heal:
        """Test effect healing one HP per tick until finished."""

        def __init__(self, fight):
            """Bind effect to the fight."""
            self.fight = fight
            self.ticks = 0
            self.finished = False

        def tick(self, dt):
            """Apply one tick and finish after the first tick."""
            self.ticks += 1
            self.finished = True

    monkeypatch.setitem(FIGHT_EFFECT_FACTORIES, "test_potion", _Heal)
    fight = _fight(loadout=["test_potion", None, None])
    assert fight.use_slot(0) == (0, "test_potion")
    assert fight.hero_loadout == [None, None, None]
    assert len(fight.active_effects) == 1
    effect = fight.active_effects[0]
    fight.step(0.01)
    assert effect.ticks == 1
    assert fight.active_effects == []


def test_progression_constants_are_exported():
    """Profile and fight share sensible progression constants."""
    assert FIGHT_REACH_STEP == 4.0
    assert FIGHT_POWER_STEP == 2.0
