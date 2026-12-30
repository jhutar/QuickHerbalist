"""Headless tests for the Kivy-free Run module: rules, entities, effects, hints."""

from unittest.mock import patch

import pytest

from quick_herbalist.core.level_config import EntityDefinition, LevelDefinition
from quick_herbalist.potions import Recipe
from quick_herbalist.run import (
    ENTITY_REGISTRY,
    ENTITY_TYPES,
    HINT_TRIGGER_DEPTH,
    SPAWN_POSITION_RETRIES,
    ActiveEffect,
    Flower,
    Hill,
    HintDue,
    MagnetEffect,
    Outcome,
    Rock,
    Run,
    SpawnPacer,
    Spider,
    SpriteGeometry,
    Stone,
    rects_overlap,
)

DEFAULT_GEOMETRY = SpriteGeometry(
    region_size=(64, 64),
    hitbox=(0, 0, 64, 64),
)
HERO_GEOMETRY = SpriteGeometry(
    region_size=(128, 128),
    hitbox=(0, 0, 128, 128),
)


def _geometry(*names, **overrides):
    """Build a geometry mapping for the named sprites with optional overrides."""
    mapping = {name: DEFAULT_GEOMETRY for name in names}
    mapping["hero_sprite"] = HERO_GEOMETRY
    mapping.update(overrides)
    return mapping


def _level(entities=None, **overrides):
    """Build a LevelDefinition for run tests with generous defaults."""
    entities = (
        entities if entities is not None else (EntityDefinition("flower", "lvl_flower", 1.0),)
    )
    values = {
        "name": "level1",
        "background": "lvl_bg",
        "distance": 1000.0,
        "start_speed": 3.0,
        "max_speed": 15.0,
        "entities": entities,
    }
    values.update(overrides)
    return LevelDefinition(**values)


def _run(level=None, geometry=None, **kwargs):
    """Build a Run with hints disabled by default for focused gameplay tests."""
    level = level or _level(entities=())
    kwargs.setdefault("hints_enabled", False)
    return Run(level, geometry=geometry or _geometry("lvl_flower", "lvl_stone"), **kwargs)


def _entity(cls, sprite="sprite", x=0, y=0, geometry=DEFAULT_GEOMETRY, entity_id=999):
    """Build a run entity directly for focused rule tests."""
    return cls(entity_id, sprite, x, y, geometry)


def _magnet_recipe():
    """Build a real magnetism recipe for effect wiring tests."""
    return Recipe(
        id="potion_magnetism",
        name_key="potion_magnetism_name",
        description_key="potion_magnetism_description",
        ingredients={"dandelion_sprite": 1},
        duration_seconds=30.0,
    )


def _patched_positions(xs, ys):
    """Patch random.randint: x candidates (lo>0) and y candidates (lo==0)."""
    it_x = iter(xs)
    it_y = iter(ys)

    def fake(lo, hi):
        """Y-range calls always start at 0; x-range calls start at SPAWN_X_MIN > 0."""
        if lo == 0:
            return next(it_y)
        return next(it_x)

    return patch("random.randint", side_effect=fake)


# --- Fresh run, rules, win/lose thresholds ---


def test_fresh_run_state():
    """A new run starts at zero score/distance, starting speed, alive, unfinished."""
    run = _run()
    assert run.score == 0
    assert run.distance == 0.0
    assert run.game_speed == 3.0
    assert not run.dead
    assert run.harvest == {}
    assert run.outcome is None
    assert run.entities == []
    assert run.active_effects == []
    assert not run.hint_active


def test_win_only_at_threshold():
    """step() ends with WON exactly when the win distance is reached."""
    probe = _run(_level(entities=(), distance=float("inf")))
    probe.step(0.1)
    just_below = _run(_level(entities=(), distance=probe.distance + 0.01))
    just_above = _run(_level(entities=(), distance=probe.distance - 0.01))
    events_below = just_below.step(0.1)
    events_above = just_above.step(0.1)
    assert events_below.outcome is None
    assert events_above.outcome is not None
    assert events_above.outcome.result == Outcome.WON


def test_speed_grows_per_step():
    """Speed increases as the run progresses."""
    run = _run(_level(entities=(), distance=float("inf")))
    before = run.game_speed
    run.step(1.0)
    assert run.game_speed > before


def test_speed_never_exceeds_cap():
    """Speed grows toward the cap but never goes past it; distance keeps growing."""
    run = _run(_level(entities=(), distance=float("inf"), max_speed=5.0))
    for _ in range(600):
        run.step(1.0)
        assert run.game_speed <= 5.0
    assert run.game_speed == 5.0
    distance_at_cap = run.distance
    run.step(1.0)
    assert run.distance > distance_at_cap


def test_fresh_run_resets_between_runs():
    """A new Run instance is a reset run, independent of the previous one."""
    first = _run(_level(entities=(), distance=float("inf")))
    first.step(1.0)
    first.record_collect("dandelion_sprite")
    first.damage()
    second = _run(_level(entities=(), distance=float("inf")))
    assert second.score == 0
    assert second.distance == 0.0
    assert second.game_speed == 3.0
    assert not second.dead
    assert second.harvest == {}


def test_collect_scores_without_losing():
    """Collecting raises score and harvest but never loses the run."""
    run = _run()
    run.record_collect("dandelion_sprite")
    run.record_collect("dandelion_sprite")
    assert run.score == 2
    assert not run.dead


def test_collect_tracks_per_sprite_harvest():
    """Harvest counts collected units per sprite name, for mixed flower types."""
    run = _run()
    run.record_collect("dandelion_sprite")
    run.record_collect("bluebell_sprite")
    run.record_collect("dandelion_sprite")
    assert run.score == 3
    assert run.harvest == {"dandelion_sprite": 2, "bluebell_sprite": 1}


def test_damage_marks_run_lost():
    """A damaging hit marks the run dead."""
    run = _run()
    run.damage()
    assert run.dead


def test_win_emits_outcome_once_and_stops_stepping():
    """Win outcome carries score/distance/harvest and stops further stepping."""
    run = _run(_level(entities=(), distance=0.1))
    run.record_collect("lvl_flower")
    events = run.step(1.0)
    assert events.outcome is not None
    assert events.outcome.result == Outcome.WON
    assert events.outcome.score == 1
    assert events.outcome.harvest == {"lvl_flower": 1}
    assert events.outcome.distance == run.distance
    assert run.finished is True
    assert run.step(1.0).outcome is None


# --- Entities: ids, sizes, hitboxes, overlap ---


@pytest.mark.parametrize(
    ("entity_cls", "size", "magnetic"),
    [(Flower, (64, 64), True), (Stone, (64, 53), False), (Rock, (96, 128), False)],
    ids=["flower", "stone", "rock"],
)
def test_entity_type_fields(entity_cls, size, magnetic):
    """Each entity type owns its size and magnetic flag in the run module."""
    entity = _entity(entity_cls, "sprite_name")
    assert entity.size == size
    assert entity.MAGNETIC is magnetic
    assert entity.sprite_name == "sprite_name"
    assert entity.type == entity_cls.TYPE
    assert entity.hint_triggered is False


def test_registry_types_match_keys():
    """Registry covers shipped types and each entry matches its key and class."""
    assert {"flower", "stone", "rock", "spider", "hill"} <= set(ENTITY_REGISTRY)
    assert {entry.entity_cls.TYPE for entry in ENTITY_REGISTRY.values()} == set(ENTITY_REGISTRY)
    for key, entry in ENTITY_REGISTRY.items():
        assert entry.name == key
        assert entry.hint_key
    assert {cls.TYPE for cls in ENTITY_TYPES.values()} == set(ENTITY_TYPES)


def test_hero_hitbox_uses_sprite_hitbox():
    """Hero hitbox = pos + the hero sprite's scaled region hitbox."""
    geometry = _geometry("hero_sprite", hero_sprite=SpriteGeometry((128, 128), (17, 0, 93, 128)))
    run = _run(geometry=geometry)
    assert run.hero.hitbox_rect == (run.hero.x + 17, run.hero.y, 93, 128)


@pytest.mark.parametrize(
    ("entity_cls", "sprite", "hitbox", "region", "expected"),
    [
        (Spider, "spider_sprite", (4, 1, 55, 62), (64, 64), (104, 51, 55, 62)),
        (Stone, "stone_sprite", (0, 0, 64, 64), (64, 64), (100, 50, 64, 53)),
        (Rock, "rock_sprite", (0, 0, 64, 64), (64, 64), (100, 50, 96, 128)),
    ],
    ids=["spider_inset", "stone_full_scaled_y", "rock_full_stretched"],
)
def test_entity_hitbox_rect_scaled(entity_cls, sprite, hitbox, region, expected):
    """Entity hitbox = pos + hitbox scaled by widget_size / region_size."""
    geometry = SpriteGeometry(region, hitbox)
    entity = _entity(entity_cls, sprite, 100, 50, geometry)
    assert entity.hitbox_rect == expected


def test_margin_only_overlap_does_not_collide():
    """Units overlapping only in the hero's transparent margin do NOT collide."""
    hero_geometry = SpriteGeometry((128, 128), (17, 0, 93, 128))
    run = _run(geometry=_geometry("hero_sprite", hero_sprite=hero_geometry))
    stone = _entity(Stone, "lvl_stone", run.hero.x + run.hero.size[0] - 17, run.hero.y)
    hero_rect = run.hero.hitbox_rect
    assert (
        rects_overlap((hero_rect[0], hero_rect[1], hero_rect[2], hero_rect[3]), stone.hitbox_rect)
        is False
    )
    stone.x -= 2
    assert (
        rects_overlap((hero_rect[0], hero_rect[1], hero_rect[2], hero_rect[3]), stone.hitbox_rect)
        is True
    )


def test_entity_margin_only_overlap_does_not_collide():
    """Overlap confined to an entity's transparent margin does NOT collide."""
    hero_geometry = SpriteGeometry((128, 128), (17, 0, 93, 128))
    run = _run(geometry=_geometry("hero_sprite", hero_sprite=hero_geometry))
    spider_geometry = SpriteGeometry((64, 64), (4, 1, 55, 62))
    hx, hy, hw, _hh = run.hero.hitbox_rect
    spider = _entity(Spider, "spider_sprite", hx + hw - 4, hy, spider_geometry)
    hero_rect = run.hero.hitbox_rect
    assert rects_overlap(hero_rect, spider.hitbox_rect) is False
    spider.x -= 1
    assert rects_overlap(hero_rect, spider.hitbox_rect) is True


def test_entity_scrolls_with_world_by_default():
    """The default move scrolls the entity left by the step's world speed."""
    run = _run()
    flower = _entity(Flower, "lvl_flower", 100, 10)
    run.entities.append(flower)
    run.step(1.0 / 60)
    expected_speed = min(3.0 + 0.06 / 60, 15.0)
    assert flower.x == pytest.approx(100 - expected_speed)


# --- Spawning: pacing, free positions, stable ids ---


def test_pacer_constant_without_floor():
    """Without a ramp floor the interval stays constant."""
    pacer = SpawnPacer(2.5)
    for _ in range(50):
        assert pacer.next_delay() == 2.5
    assert pacer.interval == 2.5


def test_pacer_first_delay_is_start_interval():
    """The first spawn waits the full starting interval."""
    pacer = SpawnPacer(3.0, ramp_to=0.05)
    assert pacer.next_delay() == 3.0


def test_pacer_ramps_down_to_floor():
    """Repeated calls decay the interval toward the floor, never below."""
    pacer = SpawnPacer(3.0, ramp_to=0.05)
    for _ in range(1000):
        delay = pacer.next_delay()
        assert delay >= 0.05
    assert pacer.interval == 0.05


def test_pacer_never_increases():
    """Ramping only shrinks the interval; it never grows back."""
    pacer = SpawnPacer(3.0, ramp_to=0.05)
    previous = 3.0
    for _ in range(200):
        delay = pacer.next_delay()
        assert delay <= previous
        previous = delay


def test_spawn_entity_does_not_overlap_existing_entity():
    """Spawning skips an overlapping candidate and uses the next free position."""
    level = _level((EntityDefinition("flower", "lvl_flower", 0.5),))
    run = _run(level)
    existing = _entity(Stone, "lvl_stone", 920, 100)
    run.entities.append(existing)
    run._specs[0].remaining = 0.0

    with _patched_positions([120, 150], [100, 200]):
        run.step(0.0)

    assert len(run.entities) == 2
    flower = run.entities[-1]
    assert isinstance(flower, Flower)
    assert flower.pos == (950, 200)


def test_spawn_skipped_when_all_candidates_overlap():
    """Spawning skips (no entity, no crash) when every candidate overlaps."""
    xs = [120] * SPAWN_POSITION_RETRIES
    ys = [100] * SPAWN_POSITION_RETRIES
    level = _level((EntityDefinition("flower", "lvl_flower", 0.5),))
    run = _run(level)
    run.entities.append(_entity(Stone, "lvl_stone", 920, 100))
    run._specs[0].remaining = 0.0

    with _patched_positions(xs, ys):
        run.step(0.0)

    assert len(run.entities) == 1


def test_spawn_position_rejects_overlapping_spot():
    """Spawn overlap uses full entity rect against live entity hitboxes."""
    run = _run()
    run.entities.append(_entity(Stone, "lvl_stone", 900, 100))
    assert run._spawn_position(Stone) is not None
    flower = Flower
    assert run._spawn_position(flower) is not None
    candidate_overlap = (900, 100, 32, 32)
    assert rects_overlap(candidate_overlap, run.entities[0].hitbox_rect) is True
    assert rects_overlap((964, 100, 32, 32), run.entities[0].hitbox_rect) is False
    assert rects_overlap((900, 153, 32, 32), run.entities[0].hitbox_rect) is False


def test_spawned_entities_get_stable_unique_ids():
    """Each spawned entity has a unique stable id for view widget mapping."""
    level = _level((EntityDefinition("flower", "lvl_flower", 0.5),))
    run = _run(level)
    with _patched_positions([120, 150], [100, 200]):
        run.step(0.5)
        first_id = run.entities[0].id
        run.step(0.5)
    assert [entity.id for entity in run.entities] == [first_id, first_id + 1]


def test_spawn_uses_level_sprite_names():
    """Entity sprites come from the level definition, not hardcoded names."""
    level = _level((EntityDefinition("flower", "lvl_flower", 0.5),))
    run = _run(level)
    with _patched_positions([120], [100]):
        run.step(0.5)
    assert run.entities[0].sprite_name == "lvl_flower"


def test_spawn_deferred_while_hint_open():
    """A spawn due while a hint pauses the run is deferred, not dropped."""
    level = _level((EntityDefinition("flower", "lvl_flower", 1.0),))
    run = _run(level, hints_enabled=True)
    run.active_hint = HintDue("stone", "lvl_stone")

    run.step(2.0)
    assert run.entities == []

    run.dismiss_hint()
    run.step(1.0)
    assert len(run.entities) == 1


def test_unknown_entity_type_raises():
    """A levels.yaml type missing from ENTITY_TYPES fails fast at run build."""
    level = _level((EntityDefinition("ghost", "lvl_flower", 1.0),))
    with pytest.raises(ValueError, match="unknown entity type 'ghost'"):
        _run(level)


def test_missing_geometry_raises():
    """A sprite missing from the geometry lookup fails fast."""
    with pytest.raises(ValueError, match="missing sprite geometry for 'hero_sprite'"):
        Run(_level(), geometry={})


# --- Collision outcomes ---


def test_collect_hit_adds_score_and_removes_entity():
    """A collected flower adds score/harvest, emits event, and despawns."""
    run = _run()
    flower = _entity(Flower, "lvl_flower", run.hero.x, run.hero.y)
    run.entities.append(flower)
    events = run.step(0.0)
    assert run.score == 1
    assert run.harvest == {"lvl_flower": 1}
    assert events.collected == ["lvl_flower"]
    assert run.entities == []


@pytest.mark.parametrize(
    ("entity_cls", "expected_size"),
    [(Stone, (64, 53)), (Rock, (96, 128))],
    ids=["stone", "rock"],
)
def test_damage_hit_ends_run(entity_cls, expected_size):
    """A damaging entity ends the run with LOST, despawns, and keeps its size."""
    run = _run()
    entity = _entity(entity_cls, "lvl_stone", run.hero.x, run.hero.y)
    run.entities.append(entity)
    assert entity.size == expected_size
    events = run.step(0.0)
    assert run.dead is True
    assert events.damaged is True
    assert events.outcome is not None
    assert events.outcome.result == Outcome.LOST
    assert run.entities == []


def test_spider_collision_starts_fight_and_despawns():
    """Touching a fightable spider emits a fight event instead of ending the run."""
    run = _run()
    spider = _entity(Spider, "spider_sprite", run.hero.x, run.hero.y)
    run.entities.append(spider)
    events = run.step(0.0)
    assert run.dead is False
    assert events.damaged is False
    assert events.fight_started is not None
    assert events.fight_started.entity_type == "spider"
    assert events.fight_started.sprite_name == "spider_sprite"
    assert events.outcome is None
    assert run.entities == []


def test_loadout_property_returns_copy_and_clear_slot():
    """Fight integration can inspect and clear remaining run slots."""
    run = _run(loadout=["potion_magnetism", None, None])
    loadout = run.loadout
    loadout[0] = None
    assert run.loadout[0] == "potion_magnetism"
    run.clear_loadout_slot(0)
    assert run.loadout == [None, None, None]
    with pytest.raises(ValueError):
        run.clear_loadout_slot(3)


def test_offscreen_entity_is_culled():
    """An entity that scrolled off-screen is removed without a collision."""
    run = _run()
    flower = _entity(Flower, "lvl_flower", -100, 10)
    run.entities.append(flower)
    run.step(1.0 / 60)
    assert run.entities == []


def test_enter_fires_only_on_overlap_transition():
    """on_enter fires once when overlap starts, not on continuing frames."""
    run = _run()
    flower = _entity(Flower, "lvl_flower", run.hero.x, run.hero.y)
    run.entities.append(flower)
    run.step(0.0)
    assert run.score == 1
    flower.done = False
    run.entities.append(flower)
    run.step(0.0)
    assert run.score == 1


def test_spider_chases_hero_vertically():
    """Spider scrolls at 40% of world speed and steers toward the hero center."""
    run = _run()
    spider = _entity(Spider, "lvl_stone", 400, run.hero.center_y - 50)
    run.entities.append(spider)
    run.step(1.0 / 60)
    speed = min(3.0 + 0.06 / 60, 15.0)
    assert spider.x == pytest.approx(400 - speed * 0.4)
    assert spider.y == pytest.approx(run.hero.center_y - 50 + 1.5)

    below = _entity(Spider, "lvl_stone", 400, run.hero.center_y + 100)
    run.entities.append(below)
    run.step(1.0 / 60)
    assert below.y < run.hero.center_y + 100


def test_hill_halves_hero_step_and_survives_overlap():
    """A hill slows the hero while inside it and keeps scrolling, undamaged."""
    run = _run()
    hill = _entity(Hill, "lvl_bg", run.hero.x, run.hero.y)
    hill.overlapping = True
    run.entities.append(hill)
    run.set_move("up", True)
    start_y = run.hero.y
    run.step(1.0 / 60)
    assert run.hero.y == start_y + 3.0
    assert hill in run.entities
    assert run.dead is False


def test_hero_moves_full_step_without_slowing_entity():
    """Baseline: with no overlapping entity the hero takes the full step."""
    run = _run()
    run.set_move("up", True)
    start_y = run.hero.y
    run.step(1.0 / 60)
    assert run.hero.y == start_y + 6.0


def test_hero_touch_movement_stops_near_target():
    """Touch movement moves the hero toward target_y and stops within 2 px."""
    run = _run()
    start_y = run.hero.y
    run.start_touch(run.hero.center_y + 6)
    run.step(1.0 / 60)
    assert run.hero.y == start_y + 6
    assert run.touch_active is True
    run.end_touch()
    assert run.touch_active is False


# --- Potion effects ---


def test_hotkey_uses_filled_slot_and_activates_effect():
    """Using a filled slot consumes it and starts the timed effect."""
    run = _run(
        recipes=[_magnet_recipe()],
        loadout=["potion_magnetism", None, None],
    )
    events = run.use_slot(0)
    assert events.slot_used == (0, "potion_magnetism")
    assert len(run.active_effects) == 1
    assert run.active_effects[0].potion_id == "potion_magnetism"
    assert run.active_effects[0].remaining == 30.0
    assert isinstance(run.active_effects[0].effect, MagnetEffect)
    assert run.use_slot(0).slot_used is None


def test_hotkey_with_empty_slot_is_noop():
    """Using an empty slot does nothing and returns no slot event."""
    run = _run(loadout=[None, None, None])
    events = run.use_slot(1)
    assert events.slot_used is None
    assert run.active_effects == []


def test_hotkey_unknown_potion_skips_effect():
    """A slot holding a potion without a recipe is not consumed and adds no effect."""
    run = _run(recipes=[_magnet_recipe()], loadout=["potion_gone", None, None])
    events = run.use_slot(0)
    assert events.slot_used is None
    assert run.active_effects == []


def test_potion_without_registered_effect_is_consumed_and_listed():
    """A potion with a recipe but no effect factory is consumed, listed, inert."""
    bubble = Recipe(
        id="potion_bubble",
        name_key="potion_bubble_name",
        description_key="potion_bubble_description",
        ingredients={"dandelion_sprite": 1},
        duration_seconds=10.0,
    )
    run = _run(recipes=[bubble], loadout=["potion_bubble", None, None])
    events = run.use_slot(0)
    assert events.slot_used == (0, "potion_bubble")
    assert len(run.active_effects) == 1
    assert run.active_effects[0].effect is None
    run.step(1.0)
    assert run.active_effects[0].remaining == 9.0


@pytest.mark.parametrize(
    ("tick", "expected_pull"),
    [(1.0, 3.0), (2.0, 6.0)],
    ids=["one_tick", "frame_factor_scales"],
)
def test_magnet_pull_at_edge_of_radius(tick, expected_pull):
    """At the 100 px radius edge the pull is ~3 px/tick, scaled by frame factor."""
    run = _run()
    px, py = run.hero.pos
    center_x, center_y = px + run.hero.size[0] / 2, py + run.hero.size[1] / 2
    flower = _entity(Flower, "lvl_flower", center_x + 100 - 32, center_y - 32)
    run.entities = [flower]
    MagnetEffect(run.hero, run.entities).tick(tick)
    assert flower.pos == (
        pytest.approx(center_x + 100 - expected_pull - 32),
        pytest.approx(center_y - 32),
    )


def test_magnet_pulls_near_flower_fast_and_vertically():
    """Pull speed scales up near the player and works along the vertical axis."""
    run = _run()
    px, py = run.hero.pos
    center_x, center_y = px + run.hero.size[0] / 2, py + run.hero.size[1] / 2
    near = _entity(Flower, "lvl_flower", center_x + 50 - 32, center_y - 32)
    below = _entity(Flower, "lvl_flower", center_x - 32, center_y + 60 - 32)
    run.entities = [near, below]
    MagnetEffect(run.hero, run.entities).tick(1.0)
    assert near.pos[0] == pytest.approx(center_x + 50 - 16.5 - 32)
    assert below.pos[1] == pytest.approx(center_y + 60 - 13.8 - 32)


def test_magnet_ignores_non_magnetic_entities_and_far_flowers():
    """Flowers beyond 100 px and non-magnetic entities are untouched."""
    run = _run()
    px, py = run.hero.pos
    center_x, center_y = px + run.hero.size[0] / 2, py + run.hero.size[1] / 2
    far = _entity(Flower, "lvl_flower", center_x + 150 - 32, center_y - 32)
    stone = _entity(Stone, "lvl_stone", center_x + 50 - 32, center_y - 53)
    run.entities = [far, stone]
    MagnetEffect(run.hero, run.entities).tick(1.0)
    assert far.pos == (center_x + 150 - 32, center_y - 32)
    assert stone.pos == (center_x + 50 - 32, center_y - 53)


def test_effects_stack_across_slots():
    """Using two different slots starts two independent timed effects."""
    run = _run(
        recipes=[_magnet_recipe()],
        loadout=["potion_magnetism", "potion_magnetism", None],
    )
    run.use_slot(0)
    run.use_slot(1)
    assert [effect.potion_id for effect in run.active_effects] == [
        "potion_magnetism",
        "potion_magnetism",
    ]
    assert [effect.remaining for effect in run.active_effects] == [30.0, 30.0]


def test_effect_expires_after_countdown():
    """An effect dropped by the countdown is removed."""
    run = _run()
    run.active_effects = [ActiveEffect("potion_magnetism", 0.5, None)]
    run.step(1.0)
    assert run.active_effects == []


def test_effect_remaining_counts_down_by_dt():
    """Effect remaining time decreases by dt and survives whole seconds."""
    run = _run()
    run.active_effects = [ActiveEffect("potion_magnetism", 12.5, None)]
    run.step(0.5)
    assert [effect.remaining for effect in run.active_effects] == [12.0]


def test_use_slot_ignored_while_hint_active_or_finished():
    """Slot use is gated by hint pause and finished outcome."""
    run = _run(
        recipes=[_magnet_recipe()],
        loadout=["potion_magnetism", None, None],
    )
    run.active_hint = HintDue("stone", "lvl_stone")
    assert run.use_slot(0).slot_used is None
    assert run.active_effects == []
    run.active_hint = None
    run.damage()
    run.step(0.0)
    assert run.use_slot(0).slot_used is None
    assert run.active_effects == []


# --- First-seen tutorial hints ---


def _hint_run(**kwargs):
    """Build a hint-enabled run with no level spawns."""
    return Run(_level(entities=()), geometry=_geometry("lvl_stone", "hill_sprite"), **kwargs)


def test_new_entities_start_untriggered():
    """Each spawned instance gets its own one-shot hint trigger flag, off."""
    stone = _entity(Stone, "stone_sprite", 900, 10)
    assert stone.hint_triggered is False


def test_hint_triggers_at_100px_into_viewport():
    """An unseen entity past the trigger line queues, shows, and fires event."""
    run = _hint_run(hints_enabled=True)
    stone = _entity(Stone, "stone_sprite", 800 - HINT_TRIGGER_DEPTH, 10)
    run.entities.append(stone)
    events = run.step(0.0)
    assert run.hint_active is True
    assert run.active_hint == HintDue("stone", "stone_sprite")
    assert events.hints_triggered == [HintDue("stone", "stone_sprite")]
    assert events.hint_shown == HintDue("stone", "stone_sprite")
    assert run.hint_queue == []
    assert stone.hint_triggered is True


def test_hint_not_triggered_before_line():
    """An entity still inside the HINT_TRIGGER_DEPTH band shows no hint."""
    run = _hint_run(hints_enabled=True)
    stone = _entity(Stone, "stone_sprite", 800 - HINT_TRIGGER_DEPTH + 1, 10)
    run.entities.append(stone)
    events = run.step(0.0)
    assert run.hint_active is False
    assert events.hints_triggered == []
    assert stone.hint_triggered is False


def test_hint_is_one_shot_per_instance():
    """A triggered instance never re-queues, even if it re-enters the band."""
    run = _hint_run(hints_enabled=True)
    stone = _entity(Stone, "stone_sprite", 800 - HINT_TRIGGER_DEPTH, 10)
    run.entities.append(stone)
    run.step(0.0)
    run.dismiss_hint()
    stone.hint_triggered = False
    stone.x = 800 - HINT_TRIGGER_DEPTH
    events = run.step(0.0)
    # Same type was already marked seen internally; no new hint is shown.
    assert run.hint_active is False
    assert events.hints_triggered == []


def test_hint_skipped_for_seen_type():
    """A type already in the character's seen-set never shows its hint."""
    run = _hint_run(hints_enabled=True, seen_entities=["stone"])
    stone = _entity(Stone, "stone_sprite", 800 - HINT_TRIGGER_DEPTH, 10)
    run.entities.append(stone)
    events = run.step(0.0)
    assert run.hint_active is False
    assert events.hints_triggered == []


def test_hints_disabled_shows_nothing():
    """hints_enabled=False short-circuits the whole hint check."""
    run = _hint_run(hints_enabled=False)
    stone = _entity(Stone, "stone_sprite", 800 - HINT_TRIGGER_DEPTH, 10)
    run.entities.append(stone)
    events = run.step(0.0)
    assert run.hint_active is False
    assert events.hints_triggered == []
    assert stone.hint_triggered is False


def test_same_frame_batch_shows_hints_in_sequence():
    """Two unseen types crossing in one frame queue both, shown one after other."""
    run = _hint_run(hints_enabled=True)
    stone = _entity(Stone, "stone_sprite", 800 - HINT_TRIGGER_DEPTH, 10)
    hill = _entity(Hill, "hill_sprite", 800 - HINT_TRIGGER_DEPTH, 200)
    run.entities.extend([stone, hill])
    events = run.step(0.0)
    assert run.hint_active is True
    assert run.active_hint == HintDue("stone", "stone_sprite")
    assert run.hint_queue == [HintDue("hill", "hill_sprite")]
    assert len(events.hints_triggered) == 2

    dismiss = run.dismiss_hint()
    assert run.hint_active is True
    assert run.active_hint == HintDue("hill", "hill_sprite")
    assert dismiss.hint_shown == HintDue("hill", "hill_sprite")

    dismiss = run.dismiss_hint()
    assert run.hint_active is False
    assert dismiss.hint_shown is None


def test_update_skipped_while_hint_open():
    """The run is fully paused while a hint box is on screen."""
    run = _hint_run(hints_enabled=True)
    stone = _entity(Stone, "stone_sprite", 800 - HINT_TRIGGER_DEPTH, 10)
    run.entities.append(stone)
    run.step(0.0)
    assert run.hint_active is True
    x_before = stone.x
    events = run.step(1.0)
    assert stone.x == x_before
    assert events.hints_triggered == []
    assert run.active_hint is not None


def test_close_hints_clears_active_and_queue():
    """close_hints drops the open hint and queued hints without events."""
    run = _hint_run(hints_enabled=True)
    stone = _entity(Stone, "stone_sprite", 800 - HINT_TRIGGER_DEPTH, 10)
    hill = _entity(Hill, "hill_sprite", 800 - HINT_TRIGGER_DEPTH, 200)
    run.entities.extend([stone, hill])
    run.step(0.0)
    run.close_hints()
    assert run.hint_active is False
    assert run.hint_queue == []


# --- Input gating and movement ---


def test_set_move_rejects_unknown_direction():
    """set_move only accepts 'up' and 'down'."""
    run = _run()
    with pytest.raises(ValueError, match="direction must be"):
        run.set_move("left", True)


def test_input_ignored_while_hint_active():
    """Movement and touch input are ignored while a hint pauses the run."""
    run = _run()
    run.active_hint = HintDue("stone", "lvl_stone")
    run.set_move("up", True)
    run.start_touch(100)
    assert run.moving_up is False
    assert run.touch_active is False


def test_key_release_clears_movement_while_hint_active():
    """Releasing a held key during a hint must clear movement before resuming."""
    run = _run()
    run.set_move("down", True)
    run.active_hint = HintDue("stone", "lvl_stone")
    run.set_move("down", False)
    assert run.moving_down is False
    run.dismiss_hint()
    assert run.moving_down is False
