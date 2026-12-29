"""Unit tests for the basic fight AI controller."""

from quick_herbalist.fight import Fight
from quick_herbalist.fight_ai import FightAI
from quick_herbalist.run import SpriteGeometry

HERO_GEOMETRY = SpriteGeometry(region_size=(128, 128), hitbox=(17, 0, 93, 128))
SPIDER_GEOMETRY = SpriteGeometry(region_size=(64, 64), hitbox=(9.5, 7.2, 44, 49.6))


class _FixedRng:
    """Random generator double returning a fixed value."""

    def __init__(self, value):
        """Store the value to return."""
        self.value = value

    def random(self):
        """Return the configured value."""
        return self.value


def _fight(rng_value=1.0):
    """Build a fight whose AI never blocks unless the test asks."""
    ai = FightAI(rng=_FixedRng(rng_value))
    return Fight(
        hero_geometry=HERO_GEOMETRY,
        enemy_geometry=SPIDER_GEOMETRY,
        ai=ai,
    )


def _place_in_reach(fight):
    """Place fighters so both can reach each other."""
    fight.hero.x = 100.0
    fight.hero.y = 236.0
    fight.enemy.x = 250.0
    fight.enemy.y = 268.0


def test_ai_chases_hero_horizontally_and_vertically():
    """Far away enemy moves left toward the hero and aligns vertically."""
    fight = _fight()
    fight.hero.x = 100.0
    fight.hero.y = 100.0
    fight.enemy.x = 500.0
    fight.enemy.y = 400.0
    start_x, start_y = fight.enemy.x, fight.enemy.y
    for _ in range(10):
        fight.step(0.1)
    assert fight.enemy.x < start_x
    assert fight.enemy.y < start_y


def test_ai_strikes_when_hero_in_reach():
    """Enemy attacks once the hero is within strike reach."""
    fight = _fight()
    _place_in_reach(fight)
    for _ in range(2):
        fight.step(0.0)
    assert fight.enemy.striking is True


def test_ai_blocks_when_close_roll_succeeds():
    """A successful 30% roll starts a held block."""
    fight = _fight(rng_value=0.0)
    _place_in_reach(fight)
    fight.step(0.0)
    assert fight.enemy.blocking is True


def test_ai_does_not_block_when_roll_fails():
    """A failed block roll leaves the enemy free to chase/attack."""
    fight = _fight(rng_value=0.99)
    _place_in_reach(fight)
    fight.step(0.0)
    assert fight.enemy.blocking is False


def test_ai_does_not_roll_block_when_hero_far():
    """No block roll succeeds while the hero cannot reach the enemy."""
    fight = _fight(rng_value=0.0)
    fight.hero.x = 100.0
    fight.enemy.x = 650.0
    fight.step(0.0)
    assert fight.enemy.blocking is False


def test_ai_retreats_after_being_hit():
    """After taking damage the enemy takes a short step back."""
    fight = _fight(rng_value=0.99)
    _place_in_reach(fight)
    fight.request_strike()
    fight.step(0.0)
    fight.step(0.12)
    hit_x = fight.enemy.x
    assert fight.enemy.hp < 100.0
    for _ in range(30):
        fight.step(1.0 / 60)
    assert fight.enemy.x > hit_x + 30.0


def test_ai_has_no_actions_when_fight_finished():
    """The AI returns neutral controls after the fight outcome is decided."""
    fight = _fight(rng_value=0.0)
    fight.enemy.hp = 0.0
    fight.step(0.0)
    assert fight.finished is True
    x = fight.enemy.x
    for _ in range(10):
        fight.step(1.0 / 60)
    assert fight.enemy.x == x


def test_ai_retreats_periodically_without_being_hit():
    """Enemy occasionally steps back on its own so it does not press constantly."""
    fight = _fight(rng_value=0.99)
    _place_in_reach(fight)
    ai = fight.ai
    moves = [ai.update(fight, 0.1).move_x for _ in range(50)]
    assert 1 in moves
    assert moves.count(1) < 10
    assert moves.index(1) >= 20


def test_ai_does_not_retreat_voluntarily_when_hero_far():
    """The periodic retreat timer does not make the enemy run away from afar."""
    fight = _fight(rng_value=0.99)
    fight.hero.x = 100.0
    fight.enemy.x = 650.0
    ai = fight.ai
    moves = [ai.update(fight, 0.1).move_x for _ in range(50)]
    assert 1 not in moves
