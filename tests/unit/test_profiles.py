import os

import pytest
import yaml

from quick_herbalist.potions import BrewOutcome, Recipe
from quick_herbalist.profile_store import YamlProfileStore
from quick_herbalist.profiles import ProfileError, ProfileErrorCode, ProfileManager


def _manager(config_dir):
    """Build a ProfileManager backed by the desktop YAML store in config_dir."""
    return ProfileManager(YamlProfileStore(config_dir))


@pytest.fixture
def temp_config_dir(tmp_path):
    return str(tmp_path)


def test_profile_manager_init_default(temp_config_dir):
    # Setup manager
    pm = _manager(temp_config_dir)

    # Assert directory and default config file are created
    assert os.path.exists(os.path.join(temp_config_dir, "config.yaml"))

    # Verify default state values
    assert pm.active_character_name is None
    assert pm.settings["fps"] == 60
    assert pm.settings["win_distance"] == 1000.0
    assert pm.settings["game_speed_start"] == 3.0
    assert pm.settings["locale"] == "system"
    assert pm.characters == {}
    assert pm.active_character is None


def test_profile_manager_locale_save_roundtrip(temp_config_dir):
    # Changing settings.locale must persist to config.yaml and load back
    pm = _manager(temp_config_dir)
    pm.settings["locale"] = "cs"
    pm.save_config()

    pm2 = _manager(temp_config_dir)

    assert pm2.settings["locale"] == "cs"
    with open(os.path.join(temp_config_dir, "config.yaml"), encoding="utf-8") as f:
        assert yaml.safe_load(f)["settings"]["locale"] == "cs"


def test_profile_manager_locale_default_system(temp_config_dir):
    # Config without the locale key must fall back to the system default
    config_path = os.path.join(temp_config_dir, "config.yaml")
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump({"active_character": None, "settings": {"fps": 60}}, f)

    pm = _manager(temp_config_dir)

    assert pm.settings["locale"] == "system"


def test_profile_manager_fallback_on_corrupt_yaml(temp_config_dir):
    # Create corrupted config.yaml
    config_path = os.path.join(temp_config_dir, "config.yaml")
    os.makedirs(temp_config_dir, exist_ok=True)
    with open(config_path, "w", encoding="utf-8") as f:
        f.write("{invalid: yaml: parsing: error:")

    pm = _manager(temp_config_dir)

    # Assert values fallback to default structure safely instead of crashing
    assert pm.active_character_name is None
    assert pm.settings["fps"] == 60
    assert pm.characters == {}

    # Assert valid yaml written on fallback recovery
    with open(config_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
        assert isinstance(data, dict)
        assert data["active_character"] is None


def test_profile_manager_partial_missing_fields_recovery(temp_config_dir):
    # Save a configuration with missing settings and characters keys
    config_path = os.path.join(temp_config_dir, "config.yaml")
    os.makedirs(temp_config_dir, exist_ok=True)

    data = {"active_character": "MissingKeysHero"}
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(data, f)

    pm = _manager(temp_config_dir)

    # Assert it falls back gracefully for individual missing components
    assert pm.active_character_name == "MissingKeysHero"
    assert pm.settings["fps"] == 60
    assert pm.characters == {}


# --- User Story 1 (US1) Test Cases ---


def test_profile_manager_create_character_success(temp_config_dir):
    pm = _manager(temp_config_dir)

    # Create valid character
    pm.create_character("HerbalistMax")

    # Assert it is saved in characters dictionary with default values
    assert "HerbalistMax" in pm.characters
    char = pm.characters["HerbalistMax"]
    assert char["name"] == "HerbalistMax"
    assert char["levels_completed"] == 0
    assert char["inventory"] == {}

    # Assert it is set as the active character
    assert pm.active_character_name == "HerbalistMax"
    assert pm.active_character == char

    # Assert saved to file
    pm2 = _manager(temp_config_dir)
    assert "HerbalistMax" in pm2.characters
    assert pm2.active_character_name == "HerbalistMax"


def test_profile_manager_create_character_validations(temp_config_dir):
    pm = _manager(temp_config_dir)

    # Rejects empty name
    with pytest.raises(ProfileError) as exc_info:
        pm.create_character("")
    assert exc_info.value.code is ProfileErrorCode.EMPTY_NAME

    # Rejects whitespace-only name
    with pytest.raises(ProfileError) as exc_info:
        pm.create_character("   ")
    assert exc_info.value.code is ProfileErrorCode.EMPTY_NAME

    # Rejects None name
    with pytest.raises(ProfileError) as exc_info:
        pm.create_character(None)
    assert exc_info.value.code is ProfileErrorCode.EMPTY_NAME

    # Rejects duplicate name
    pm.create_character("UniqueName")
    with pytest.raises(ProfileError) as exc_info:
        pm.create_character("UniqueName")
    assert exc_info.value.code is ProfileErrorCode.DUPLICATE_CHARACTER

    # Rejects duplicate name with leading/trailing whitespaces (since it gets stripped)
    with pytest.raises(ProfileError) as exc_info:
        pm.create_character(" UniqueName ")
    assert exc_info.value.code is ProfileErrorCode.DUPLICATE_CHARACTER


def test_profile_manager_select_character_success(temp_config_dir):
    pm = _manager(temp_config_dir)

    pm.create_character("Hero1")
    pm.create_character("Hero2")

    # Select Hero1
    pm.select_character("Hero1")
    assert pm.active_character_name == "Hero1"
    assert pm.active_character["name"] == "Hero1"

    # Select Hero2
    pm.select_character("Hero2")
    assert pm.active_character_name == "Hero2"
    assert pm.active_character["name"] == "Hero2"


def test_profile_manager_select_character_not_found(temp_config_dir):
    pm = _manager(temp_config_dir)

    # Select non-existent character
    with pytest.raises(ProfileError) as exc_info:
        pm.select_character("FakeHero")
    assert exc_info.value.code is ProfileErrorCode.CHARACTER_NOT_FOUND


# --- User Story 2 (US2) Test Cases ---


@pytest.mark.parametrize("method", ["complete_level", "add_flowers", "add_potion"])
def test_profile_manager_requires_active_character(temp_config_dir, method):
    # Progress and inventory mutations fail fast without an active character
    pm = _manager(temp_config_dir)
    args = {"add_flowers": ("dandelion_sprite", 10), "add_potion": ("potion_magnetism",)}.get(
        method, ()
    )

    with pytest.raises(ProfileError) as exc_info:
        getattr(pm, method)(*args)
    assert exc_info.value.code is ProfileErrorCode.NO_ACTIVE_CHARACTER


def test_profile_manager_add_flowers_invalid_flower_count(temp_config_dir):
    pm = _manager(temp_config_dir)

    pm.create_character("HerbalistMax")

    # Reject negative
    with pytest.raises(ProfileError) as exc_info:
        pm.add_flowers("dandelion_sprite", -1)
    assert exc_info.value.code is ProfileErrorCode.INVALID_FLOWER_COUNT

    # Reject string
    with pytest.raises(ProfileError) as exc_info:
        pm.add_flowers("dandelion_sprite", "five")
    assert exc_info.value.code is ProfileErrorCode.INVALID_FLOWER_COUNT

    # Reject float
    with pytest.raises(ProfileError) as exc_info:
        pm.add_flowers("dandelion_sprite", 3.5)
    assert exc_info.value.code is ProfileErrorCode.INVALID_FLOWER_COUNT

    # Reject None
    with pytest.raises(ProfileError) as exc_info:
        pm.add_flowers("dandelion_sprite", None)
    assert exc_info.value.code is ProfileErrorCode.INVALID_FLOWER_COUNT

    # Reject boolean
    with pytest.raises(ProfileError) as exc_info:
        pm.add_flowers("dandelion_sprite", True)
    assert exc_info.value.code is ProfileErrorCode.INVALID_FLOWER_COUNT


def test_profile_manager_add_flowers_invalid_sprite_name(temp_config_dir):
    pm = _manager(temp_config_dir)

    pm.create_character("HerbalistMax")

    # Reject empty string
    with pytest.raises(ProfileError) as exc_info:
        pm.add_flowers("", 5)
    assert exc_info.value.code is ProfileErrorCode.INVALID_SPRITE_NAME

    # Reject non-string
    with pytest.raises(ProfileError) as exc_info:
        pm.add_flowers(None, 5)
    assert exc_info.value.code is ProfileErrorCode.INVALID_SPRITE_NAME


def test_profile_manager_complete_level_success(temp_config_dir):
    # complete_level increments the count, advances the next level, and persists
    pm = _manager(temp_config_dir)

    pm.create_character("HerbalistMax")

    assert pm.next_level_number() == 1
    pm.complete_level()
    char = pm.characters["HerbalistMax"]
    assert char["levels_completed"] == 1
    assert pm.next_level_number() == 2

    pm.complete_level()
    assert char["levels_completed"] == 2
    assert pm.next_level_number() == 3

    pm2 = _manager(temp_config_dir)
    char2 = pm2.characters["HerbalistMax"]
    assert char2["levels_completed"] == 2


def test_profile_manager_add_flowers_success(temp_config_dir):
    pm = _manager(temp_config_dir)

    pm.create_character("HerbalistMax")

    # Zero is valid (winning a level without collecting flowers)
    pm.add_flowers("dandelion_sprite", 0)
    assert pm.characters["HerbalistMax"]["inventory"]["dandelion_sprite"] == 0

    pm.add_flowers("dandelion_sprite", 5)
    char = pm.characters["HerbalistMax"]
    assert char["inventory"]["dandelion_sprite"] == 5

    # A second flower type accumulates separately
    pm.add_flowers("bluebell_sprite", 3)
    assert char["inventory"]["bluebell_sprite"] == 3

    pm.add_flowers("dandelion_sprite", 12)
    assert char["inventory"]["dandelion_sprite"] == 17
    assert char["inventory"]["bluebell_sprite"] == 3

    pm2 = _manager(temp_config_dir)
    char2 = pm2.characters["HerbalistMax"]
    assert char2["inventory"]["dandelion_sprite"] == 17
    assert char2["inventory"]["bluebell_sprite"] == 3


def test_next_level_number_no_active_character(temp_config_dir):
    # Without an active character the next level is 1
    pm = _manager(temp_config_dir)
    assert pm.next_level_number() == 1


def test_playable_level_numbers_no_active_character(temp_config_dir):
    # Without an active character only level 1 is playable
    pm = _manager(temp_config_dir)
    assert pm.playable_level_numbers() == [1]


def test_playable_level_numbers_tracks_completions(temp_config_dir):
    # Completed levels stay playable plus the next level
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    assert pm.playable_level_numbers() == [1]
    pm.complete_level()
    pm.complete_level()
    assert pm.playable_level_numbers() == [1, 2, 3]


def test_playable_level_numbers_capped_by_max_levels(temp_config_dir):
    # Playable list never exceeds the number of configured levels
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    pm.complete_level()
    pm.complete_level()
    assert pm.playable_level_numbers(max_levels=2) == [1, 2]


def _pm_with_character(temp_config_dir):
    """Create a profile manager with one active character."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    return pm


def test_new_character_has_potion_keys(temp_config_dir):
    # New characters start with empty potions, cauldron and 3 empty run slots
    pm = _pm_with_character(temp_config_dir)

    char = pm.active_character
    assert char["potions"] == {}
    assert char["cauldron"] == {}
    assert char["run_loadout"] == [None, None, None]


def test_add_and_get_potion(temp_config_dir):
    # Adding potions accumulates counts per potion id
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism")
    pm.add_potion("potion_magnetism", 2)

    assert pm.get_potions() == {"potion_magnetism": 3}
    assert pm.get_potion_count("potion_magnetism") == 3
    assert pm.get_potion_count("potion_other") == 0


def test_add_potion_rejects_bad_id(temp_config_dir):
    # Empty or non-string potion ids are rejected
    pm = _pm_with_character(temp_config_dir)

    for bad in ("", 5, None):
        with pytest.raises(ProfileError) as exc:
            pm.add_potion(bad)
        assert exc.value.code == ProfileErrorCode.INVALID_POTION_ID


def test_consume_potion(temp_config_dir):
    # Consuming decrements the count and drops the key at zero
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism", 2)
    pm.consume_potion("potion_magnetism")
    assert pm.get_potion_count("potion_magnetism") == 1
    pm.consume_potion("potion_magnetism")
    assert pm.get_potion_count("potion_magnetism") == 0
    assert pm.get_potions() == {}


def test_consume_potion_not_enough(temp_config_dir):
    # Consuming more than held fails fast
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism")

    with pytest.raises(ProfileError) as exc:
        pm.consume_potion("potion_magnetism", 2)
    assert exc.value.code == ProfileErrorCode.NOT_ENOUGH_POTIONS
    assert pm.get_potion_count("potion_magnetism") == 1


def test_move_flower_to_cauldron(temp_config_dir):
    # Moving a flower decrements inventory and increments the cauldron
    pm = _pm_with_character(temp_config_dir)
    pm.add_flowers("dandelion_sprite", 2)
    pm.move_flower_to_cauldron("dandelion_sprite")

    assert pm.get_inventory() == {"dandelion_sprite": 1}
    assert pm.get_cauldron() == {"dandelion_sprite": 1}


def test_move_flower_to_cauldron_not_enough(temp_config_dir):
    # Moving a flower the character does not hold fails fast
    pm = _pm_with_character(temp_config_dir)

    with pytest.raises(ProfileError) as exc:
        pm.move_flower_to_cauldron("dandelion_sprite")
    assert exc.value.code == ProfileErrorCode.NOT_ENOUGH_FLOWERS
    assert pm.get_cauldron() == {}


def test_move_cauldron_ingredient_back(temp_config_dir):
    # Removing from the cauldron returns the unit to the inventory
    pm = _pm_with_character(temp_config_dir)
    pm.add_flowers("dandelion_sprite", 2)
    pm.move_flower_to_cauldron("dandelion_sprite")
    pm.move_cauldron_ingredient_to_inventory("dandelion_sprite")

    assert pm.get_inventory() == {"dandelion_sprite": 2}
    assert pm.get_cauldron() == {}


def test_move_cauldron_ingredient_back_not_in_cauldron(temp_config_dir):
    # Removing an ingredient the cauldron does not hold fails fast
    pm = _pm_with_character(temp_config_dir)

    with pytest.raises(ProfileError) as exc:
        pm.move_cauldron_ingredient_to_inventory("dandelion_sprite")
    assert exc.value.code == ProfileErrorCode.NOT_IN_CAULDRON


def test_clear_cauldron(temp_config_dir):
    # Clearing empties the cauldron; the ingredients are lost
    pm = _pm_with_character(temp_config_dir)
    pm.add_flowers("dandelion_sprite", 2)
    pm.move_flower_to_cauldron("dandelion_sprite")
    pm.move_flower_to_cauldron("dandelion_sprite")
    pm.clear_cauldron()

    assert pm.get_cauldron() == {}
    assert pm.get_inventory() == {}


def test_assign_potion_to_first_free_slot(temp_config_dir):
    # Assigning without an index takes the first free slot and costs a potion
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism")
    pm.assign_potion_to_slot("potion_magnetism")

    assert pm.get_run_loadout() == ["potion_magnetism", None, None]
    assert pm.get_potion_count("potion_magnetism") == 0


def test_assign_same_potion_to_all_slots(temp_config_dir):
    # The same potion type may fill all three slots, costing one each
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism", 3)
    for _ in range(3):
        pm.assign_potion_to_slot("potion_magnetism")

    assert pm.get_run_loadout() == ["potion_magnetism"] * 3
    assert pm.get_potion_count("potion_magnetism") == 0


def test_assign_potion_to_specific_slot(temp_config_dir):
    # Assigning with an index targets that slot when it is free
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism")
    pm.assign_potion_to_slot("potion_magnetism", slot_index=2)

    assert pm.get_run_loadout() == [None, None, "potion_magnetism"]


def test_assign_potion_slot_taken(temp_config_dir):
    # Assigning into an occupied slot fails fast
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism", 2)
    pm.assign_potion_to_slot("potion_magnetism")

    with pytest.raises(ProfileError) as exc:
        pm.assign_potion_to_slot("potion_magnetism", slot_index=0)
    assert exc.value.code == ProfileErrorCode.RUN_SLOT_TAKEN
    assert pm.get_potion_count("potion_magnetism") == 1


def test_assign_potion_no_free_slot(temp_config_dir):
    # Filling the last slot then assigning again fails fast
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism", 4)
    for _ in range(3):
        pm.assign_potion_to_slot("potion_magnetism")

    with pytest.raises(ProfileError) as exc:
        pm.assign_potion_to_slot("potion_magnetism")
    assert exc.value.code == ProfileErrorCode.NO_FREE_RUN_SLOT
    assert pm.get_potion_count("potion_magnetism") == 1


def test_assign_potion_bad_slot_index(temp_config_dir):
    # Out-of-range or non-int slot indices are rejected
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism")

    for bad in (-1, 3, "0", True):
        with pytest.raises(ProfileError) as exc:
            pm.assign_potion_to_slot("potion_magnetism", slot_index=bad)
        assert exc.value.code == ProfileErrorCode.INVALID_SLOT_INDEX


def test_release_run_slot(temp_config_dir):
    # Releasing a slot returns the potion to the potions inventory
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism")
    pm.assign_potion_to_slot("potion_magnetism")
    pm.release_run_slot(0)

    assert pm.get_run_loadout() == [None, None, None]
    assert pm.get_potion_count("potion_magnetism") == 1


def test_release_run_slot_empty(temp_config_dir):
    # Releasing an empty slot fails fast
    pm = _pm_with_character(temp_config_dir)

    with pytest.raises(ProfileError) as exc:
        pm.release_run_slot(0)
    assert exc.value.code == ProfileErrorCode.RUN_SLOT_EMPTY


def test_use_run_slot_consumes_potion(temp_config_dir):
    # Using a slot empties it permanently; the potion is not returned to inventory
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism", 2)
    pm.assign_potion_to_slot("potion_magnetism")
    pm.use_run_slot(0)

    assert pm.get_run_loadout() == [None, None, None]
    assert pm.get_potion_count("potion_magnetism") == 1


def test_use_run_slot_persists(temp_config_dir):
    # An emptied slot stays empty across a save/load cycle
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism", 2)
    pm.assign_potion_to_slot("potion_magnetism", slot_index=2)
    pm.use_run_slot(2)

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")
    assert pm2.get_run_loadout() == [None, None, None]
    assert pm2.get_potion_count("potion_magnetism") == 1


def test_use_run_slot_empty(temp_config_dir):
    # Using an empty slot fails fast
    pm = _pm_with_character(temp_config_dir)

    with pytest.raises(ProfileError) as exc:
        pm.use_run_slot(0)
    assert exc.value.code == ProfileErrorCode.RUN_SLOT_EMPTY


def test_use_run_slot_bad_slot_index(temp_config_dir):
    # Out-of-range or non-int slot indices are rejected
    pm = _pm_with_character(temp_config_dir)
    pm.add_potion("potion_magnetism")
    pm.assign_potion_to_slot("potion_magnetism")

    for bad in (-1, 3, "0", True):
        with pytest.raises(ProfileError) as exc:
            pm.use_run_slot(bad)
        assert exc.value.code == ProfileErrorCode.INVALID_SLOT_INDEX


def test_potions_loadout_cauldron_persist_round_trip(temp_config_dir):
    # Potions, run loadout and cauldron survive a save/load cycle
    pm = _pm_with_character(temp_config_dir)
    pm.add_flowers("dandelion_sprite", 2)
    pm.move_flower_to_cauldron("dandelion_sprite")
    pm.add_potion("potion_magnetism", 2)
    pm.assign_potion_to_slot("potion_magnetism", slot_index=1)

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")

    assert pm2.get_cauldron() == {"dandelion_sprite": 1}
    assert pm2.get_inventory() == {"dandelion_sprite": 1}
    assert pm2.get_potions() == {"potion_magnetism": 1}
    assert pm2.get_run_loadout() == [None, "potion_magnetism", None]


def test_old_save_without_potion_keys_migrates(temp_config_dir):
    # Pre-potion saves load with potion keys backfilled
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    pm.active_character_name = None
    del pm.characters["herb"]["potions"]
    del pm.characters["herb"]["run_loadout"]
    del pm.characters["herb"]["cauldron"]
    pm.save_config()

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")

    assert pm2.get_potions() == {}
    assert pm2.get_run_loadout() == [None, None, None]
    assert pm2.get_cauldron() == {}


def test_create_character_sets_hint_keys(temp_config_dir):
    pm = _manager(temp_config_dir)

    pm.create_character("herb")

    char = pm.characters["herb"]
    assert char["show_hints"] is True
    assert char["seen_entities"] == []
    assert char["seen_fight_hint"] is False
    assert char["seen_potions_hint"] is False


def test_create_character_can_disable_hints(temp_config_dir):
    pm = _manager(temp_config_dir)

    pm.create_character("herb", show_hints=False)

    assert pm.characters["herb"]["show_hints"] is False
    assert pm.hints_enabled() is False


def test_old_save_without_hint_keys_migrates(temp_config_dir):
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    del pm.characters["herb"]["seen_entities"]
    del pm.characters["herb"]["show_hints"]
    del pm.characters["herb"]["seen_fight_hint"]
    del pm.characters["herb"]["seen_potions_hint"]
    pm.save_config()

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")

    assert pm2.hints_enabled() is True
    assert pm2.get_seen_entities() == []
    assert pm2.fight_hint_seen() is False
    assert pm2.should_show_fight_hint() is True
    assert pm2.potions_hint_seen() is False
    assert pm2.should_show_potions_hint() is True


def test_mark_entity_seen_round_trip(temp_config_dir):
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    pm.mark_entity_seen("stone")
    pm.mark_entity_seen("stone")  # duplicate: no double entry, no error
    pm.mark_entity_seen("hill")

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")

    assert pm2.get_seen_entities() == ["stone", "hill"]


def test_hint_accessors_without_active_character(temp_config_dir):
    pm = _manager(temp_config_dir)

    assert pm.hints_enabled() is True
    assert pm.get_seen_entities() == []
    assert pm.fight_hint_seen() is False
    assert pm.should_show_fight_hint() is True
    assert pm.potions_hint_seen() is False
    assert pm.should_show_potions_hint() is True
    pm.mark_entity_seen("stone")  # no-op, must not raise
    pm.mark_fight_hint_seen()  # no-op, must not raise
    pm.mark_potions_hint_seen()  # no-op, must not raise


def test_fight_hint_seen_round_trip_and_respects_hints_setting(temp_config_dir):
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    assert pm.should_show_fight_hint() is True

    pm.mark_fight_hint_seen()
    pm.mark_fight_hint_seen()  # duplicate: no extra save, no error

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")
    assert pm2.fight_hint_seen() is True
    assert pm2.should_show_fight_hint() is False

    pm2.create_character("no_hints", show_hints=False)
    assert pm2.should_show_fight_hint() is False


def test_potions_hint_seen_round_trip_and_respects_hints_setting(temp_config_dir):
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    assert pm.should_show_potions_hint() is True

    pm.mark_potions_hint_seen()
    pm.mark_potions_hint_seen()  # duplicate: no extra save, no error

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")
    assert pm2.potions_hint_seen() is True
    assert pm2.should_show_potions_hint() is False

    pm2.create_character("no_hints", show_hints=False)
    assert pm2.should_show_potions_hint() is False


def _brew_recipe():
    """Build the recipe used by brew tests."""
    return Recipe(
        id="potion_magnetism",
        name_key="potion_magnetism_name",
        description_key="potion_magnetism_description",
        ingredients={"dandelion_sprite": 2},
        duration_seconds=30.0,
    )


def test_brew_matching_recipe_mutates_once_and_saves_once():
    """A matching brew clears the cauldron, adds the potion, and saves exactly once."""
    store = _RecordingStore()
    pm = ProfileManager(store)
    pm.create_character("herb")
    pm.add_flowers("dandelion_sprite", 2)
    pm.move_flower_to_cauldron("dandelion_sprite")
    pm.move_flower_to_cauldron("dandelion_sprite")

    store.saves.clear()
    result = pm.brew([_brew_recipe()])

    assert result.outcome is BrewOutcome.BREWED
    assert result.recipe.id == "potion_magnetism"
    assert pm.get_cauldron() == {}
    assert pm.get_potions() == {"potion_magnetism": 1}
    assert len(store.saves) == 1


def test_brew_no_match_wastes_contents_and_saves_once():
    """A non-empty cauldron without a match clears contents and saves exactly once."""
    store = _RecordingStore()
    pm = ProfileManager(store)
    pm.create_character("herb")
    pm.add_flowers("dandelion_sprite", 1)
    pm.move_flower_to_cauldron("dandelion_sprite")

    store.saves.clear()
    result = pm.brew([_brew_recipe()])

    assert result.outcome is BrewOutcome.WASTED
    assert result.recipe is None
    assert pm.get_cauldron() == {}
    assert pm.get_potions() == {}
    assert len(store.saves) == 1


def test_brew_empty_cauldron_changes_nothing_and_does_not_save():
    """An empty cauldron returns empty without mutating or saving."""
    store = _RecordingStore()
    pm = ProfileManager(store)
    pm.create_character("herb")

    store.saves.clear()
    result = pm.brew([_brew_recipe()])

    assert result.outcome is BrewOutcome.EMPTY
    assert len(store.saves) == 0


def test_brew_requires_active_character(temp_config_dir):
    """Brewing without an active character fails fast."""
    pm = _manager(temp_config_dir)
    with pytest.raises(ProfileError) as exc_info:
        pm.brew([])
    assert exc_info.value.code is ProfileErrorCode.NO_ACTIVE_CHARACTER


class _RecordingStore:
    """In-memory profile store recording every saved document."""

    def __init__(self):
        """Start with no stored document and an empty save log."""
        self.document = None
        self.saves = []

    def load(self):
        """Return the stored document, or None before the first save."""
        return self.document

    def save(self, document):
        """Record one saved document as the current stored state."""
        self.document = document
        self.saves.append(document)


def test_public_mutations_save_once():
    store = _RecordingStore()
    pm = ProfileManager(store)
    pm.create_character("herb")
    pm.add_flowers("dandelion_sprite", 2)
    pm.add_potion("potion_magnetism")

    store.saves.clear()
    pm.move_flower_to_cauldron("dandelion_sprite")
    assert len(store.saves) == 1

    store.saves.clear()
    pm.assign_potion_to_slot("potion_magnetism", slot_index=0)
    assert len(store.saves) == 1
    assert pm.get_potions() == {}
    assert pm.get_run_loadout() == ["potion_magnetism", None, None]

    store.saves.clear()
    pm.release_run_slot(0)
    assert len(store.saves) == 1
    assert pm.get_potions() == {"potion_magnetism": 1}
    assert pm.get_run_loadout() == [None, None, None]


def test_failed_mutations_do_not_save():
    store = _RecordingStore()
    pm = ProfileManager(store)
    pm.create_character("herb")
    pm.add_potion("potion_magnetism")

    store.saves.clear()
    with pytest.raises(ProfileError):
        pm.add_flowers("dandelion_sprite", -1)
    with pytest.raises(ProfileError):
        pm.assign_potion_to_slot("missing_potion")
    assert store.saves == []
    assert pm.get_potions() == {"potion_magnetism": 1}
    assert pm.get_run_loadout() == [None, None, None]


def test_new_character_has_default_fight_stats(temp_config_dir):
    """New characters carry base reach and power in their fight block."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    assert pm.get_fight_stats() == {"reach": 60, "power": 10}
    assert pm.characters["herb"]["fight"] == {"reach": 60, "power": 10}


def test_get_fight_stats_without_active_returns_defaults(temp_config_dir):
    """No active character still reports safe base fight stats."""
    pm = _manager(temp_config_dir)
    assert pm.get_fight_stats() == {"reach": 60, "power": 10}


def test_old_save_without_fight_stats_migrates(temp_config_dir):
    """Old saves without a fight block gain defaults on load."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    del pm.characters["herb"]["fight"]
    pm.save_config()

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")

    assert pm2.get_fight_stats() == {"reach": 60, "power": 10}
    assert pm2.characters["herb"]["fight"] == {"reach": 60, "power": 10}


def test_corrupt_fight_stats_values_fall_back_to_defaults(temp_config_dir):
    """Bad fight stat values are replaced with defaults rather than crashing."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    pm.characters["herb"]["fight"] = {"reach": "bad", "power": True, "extra": 1}
    pm.save_config()

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")

    assert pm2.get_fight_stats() == {"reach": 60, "power": 10}


def test_record_fight_win_increments_both_stats_and_persists(temp_config_dir):
    """Every win adds reach and power and saves immediately."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")

    stats = pm.record_fight_win()

    assert stats == {"reach": 64, "power": 12}
    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")
    assert pm2.get_fight_stats() == {"reach": 64, "power": 12}


def test_record_fight_win_caps_stats(temp_config_dir):
    """Repeated wins stop at the reach and power caps."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    pm.characters["herb"]["fight"] = {"reach": 298, "power": 58}
    pm.save_config()

    pm.record_fight_win()
    stats = pm.record_fight_win()

    assert stats == {"reach": 300, "power": 60}
    assert pm.record_fight_win() == {"reach": 300, "power": 60}


def test_record_fight_win_requires_active_character(temp_config_dir):
    """Recording a fight win without an active character fails fast."""
    pm = _manager(temp_config_dir)
    with pytest.raises(ProfileError) as exc:
        pm.record_fight_win()
    assert exc.value.code == ProfileErrorCode.NO_ACTIVE_CHARACTER


def test_new_character_has_empty_greenhouse(temp_config_dir):
    """New characters start with an empty greenhouse list."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    assert pm.characters["herb"]["greenhouse"] == []
    assert pm.get_greenhouse() == []


def test_old_save_without_greenhouse_migrates_to_empty_list(temp_config_dir):
    """Old saves without a greenhouse key gain an empty greenhouse on load."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    del pm.characters["herb"]["greenhouse"]
    pm.save_config()

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")

    assert pm2.get_greenhouse() == []


def test_corrupt_greenhouse_entries_are_sanitized_on_load(temp_config_dir):
    """Bad coords center the flower; malformed entries are dropped on load."""
    from quick_herbalist.greenhouse import center_position

    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    pm.characters["herb"]["greenhouse"] = [
        {"sprite": "dandelion_sprite", "x": -50, "y": 100},
        "bad-entry",
        {"sprite": "bluebell_sprite", "x": 120, "y": 140},
    ]
    pm.save_config()

    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")

    center = center_position()
    assert pm2.get_greenhouse() == [
        {"sprite": "dandelion_sprite", "x": center[0], "y": center[1]},
        {"sprite": "bluebell_sprite", "x": 120.0, "y": 140.0},
    ]


def test_apply_greenhouse_state_saves_once_and_roundtrips(temp_config_dir):
    """Applying inventory and placements persists both in one save."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    placements = [{"sprite": "dandelion_sprite", "x": 100.0, "y": 150.0}]

    pm.apply_greenhouse_state({"bluebell_sprite": 2, "violet_sprite": 0}, placements)

    assert pm.get_inventory() == {"bluebell_sprite": 2}
    pm2 = _manager(temp_config_dir)
    pm2.select_character("herb")
    assert pm2.get_inventory() == {"bluebell_sprite": 2}
    assert pm2.get_greenhouse() == placements


@pytest.mark.parametrize(
    ("inventory", "placements", "code"),
    [
        ({"": 1}, [], ProfileErrorCode.INVALID_SPRITE_NAME),
        ({"dandelion_sprite": -1}, [], ProfileErrorCode.INVALID_FLOWER_COUNT),
        ({"dandelion_sprite": True}, [], ProfileErrorCode.INVALID_FLOWER_COUNT),
        ({}, "not-a-list", ProfileErrorCode.INVALID_POSITION),
        ({}, [{"sprite": "", "x": 100, "y": 100}], ProfileErrorCode.INVALID_SPRITE_NAME),
        ({}, [{"sprite": "dandelion_sprite", "x": 0, "y": 100}], ProfileErrorCode.INVALID_POSITION),
    ],
)
def test_apply_greenhouse_state_rejects_bad_state_without_saving(
    temp_config_dir, inventory, placements, code
):
    """Invalid inventory or placements raise the matching profile error code."""
    pm = _manager(temp_config_dir)
    pm.create_character("herb")
    store = _RecordingStore()
    pm._store = store

    with pytest.raises(ProfileError) as exc:
        pm.apply_greenhouse_state(inventory, placements)

    assert exc.value.code == code
    assert store.saves == []
