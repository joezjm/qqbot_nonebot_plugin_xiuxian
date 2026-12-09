"""Exercise real dungeon encounters and durable settlement in isolated databases."""

import json
from contextlib import nullcontext
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_dungeon_exit import live_manager
from tests.parameter_cases_team_leave import integrity
from tests.parameter_cases_team_view import database_projection


def assets(probe):
    return {name: [table for table in tables if table[0]["name"] != "dungeon_explore_operations"]
            for name, tables in database_projection(probe).items()}


def resource_encounter_number(module, manager, level, exp, *, start=980000, kind="spirit_stone"):
    resolution = object.__new__(type(manager))
    resolution.__dict__.update(manager.__dict__)
    resolution.sync_current_dungeon = lambda: None
    for number in range(start, start + 500):
        operation = f"dungeon-explore:{number}:900001"
        event = resolution.trigger_event(level, exp, random_source=module._dungeon_explore_random_source(operation, "encounter"))
        if event["type"] == kind and (kind != "treasure" or event.get("drop_items")):
            return number
    raise AssertionError(("published template has no deterministic encounter", kind, level, manager.current_dungeon.id,
                          len(module.items.items), [(event.event_id, getattr(event, "drop_items", None)) for event in manager.current_dungeon.events],
                          len(module.items.get_random_id_list_by_rank_and_item_type(30, "功法"))))


def ready(probe, module, manager):
    probe.player(hp=50000, mp=10000, exp=100000)
    probe.seed(probe.context.paths.game_db, "INSERT INTO user_cd(user_id,type) SELECT '900001',0 WHERE NOT EXISTS(SELECT 1 FROM user_cd WHERE user_id='900001')")
    probe.seed(probe.context.paths.game_db, "UPDATE user_cd SET type=0 WHERE user_id='900001'")
    status = manager.get_player_status("900001")
    probe.seed(probe.context.paths.player_db,
               "UPDATE player_dungeon_status SET dungeon_status='not_started',current_layer=0 WHERE user_id='900001'")
    module.get_players_attributes("900001", None)
    return status

