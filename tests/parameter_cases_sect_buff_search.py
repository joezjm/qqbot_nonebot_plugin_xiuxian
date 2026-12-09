"""Real command-path coverage for both sect buff-search commands."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from tests.parameter_cases_sect_body import seed_sect, sect_module


def _buff(module, kind):
    config = module.config["宗门主功法参数" if kind == "main" else "宗门神通参数"]
    _, tiers = module.get_sectbufftxt(10**7, config)
    tier = tiers[0]
    key = "gf_list" if kind == "main" else "st_list"
    item_id = str(module.BuffJsonDate().get_gfpeizhi()[tier][key][0])
    item = module.items.get_data_by_item_id(item_id)
    assert item and item["name"], (kind, tier, item_id)
    return item_id, item


def _patch_random(module):
    return (
        patch.object(module.runtime_random, "randint", return_value=0),
        patch.object(module.runtime_random, "choice", side_effect=lambda values: values[0]),
    )

