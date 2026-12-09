from __future__ import annotations

from tests import mysql_client

import pytest

from nonebot_plugin_xiuxian_2.features.admin.id_swap_repository import DATABASE_ORDER
from nonebot_plugin_xiuxian_2.features.admin.qqid_candidate_repository import AdminQqidCandidateRepository, QqidCandidateSchemaError


def databases(root):
    paths = {key: root / f"{key}.db" for key in DATABASE_ORDER}
    for path in paths.values():
        with mysql_client.connect(path) as connection:
            connection.execute('CREATE TABLE "odd""table"(user_id TEXT,sect_owner TEXT,partner_id TEXT,group_id TEXT,main_id TEXT,active_id TEXT,ignored TEXT)')
    return paths


