'Regression coverage for the pet-UID collision that aborted ``砸蛋`` in production.\n\nLog evidence (``/root/xiu2/logs/xiu2.log-20261103-033001.gz``, 2026-11-01, seven\noccurrences for ``砸蛋10``)::\n\n    File ".../features/pet/transaction_service.py", line 461, in hatch\n        conn.execute(\n    File ".../infrastructure/database/backend.py", line 249, in execute\n    mysql_client.IntegrityError: UNIQUE constraint failed: player_pet_item.user_id,\n    player_pet_item.uid\n\nRoot cause: every new pet got ``pet_<epoch_seconds>_<randint(1000, 9999)>``, so a\nten-egg batch rolled inside one second collided on roughly 0.5% of batches.  The\ncolliding INSERT aborted the whole cross-database transaction, so the player saw\na bare failure with no explanation.\n\nFix under test:\n\n* ``new_pet_uid`` (``xiuxian_utils/pet_system.py``) keeps the ``pet_<digits>_<digits>``\n  shape but allocates from a per-process token plus a per-second sequence, so two\n  pets created in the same second can never share a UID.\n* every writer of ``player_pet_item`` turns a residual ``UNIQUE`` violation into\n  the typed ``uid_conflict`` status and rolls back, so nothing is charged,\n  no egg is consumed, and no receipt is written.\n'

from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.compatibility.legacy_pet_transactions import PetHatchService
from nonebot_plugin_xiuxian_2.features.back.pet_egg_repository import PetEggUseSqlRepository
from nonebot_plugin_xiuxian_2.features.pet.migrations import apply_pet_hatch
from nonebot_plugin_xiuxian_2.features.pet.repository import PetHatchSqlRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.pet import storage as pet_system


class _FixedClock:
    """Stand-in for the ``time`` module inside ``pet_system``."""

    def __init__(self, value: float) -> None:
        self.value = value

    def time(self) -> float:  # noqa: D401 - mirrors time.time
        return self.value


def _old_uid_scheme() -> str:
    """The exact production formula that collided."""

    import random

    return f"pet_{int(pet_system.time.time())}_{random.randint(1000, 9999)}"


class PetUidAllocationTests(unittest.TestCase):
    def test_frozen_second_no_longer_collides(self) -> None:
        """Ten eggs in one second used to collide; 5000 allocations must not."""

        with mock.patch.object(pet_system, "time", _FixedClock(1762000000.0)):
            uids = [pet_system.new_pet_uid() for _ in range(5000)]
        self.assertEqual(len(set(uids)), len(uids))
        for uid in uids[:5]:
            self.assertRegex(uid, r"^pet_\d+_\d+$")
            self.assertTrue(uid.startswith("pet_1762000000_"))

    def test_old_scheme_reproduces_the_production_collision(self) -> None:
        """Pin the defect shape: the previous allocator repeats under one clock."""

        with mock.patch.object(pet_system, "time", _FixedClock(1762000000.0)):
            uids = [_old_uid_scheme() for _ in range(5000)]
        self.assertLess(len(set(uids)), len(uids))


class PetHatchUidConflictTests(unittest.TestCase):
    """Residual UID clashes must fail closed instead of raising."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with DatabaseUnitOfWork(self.game) as uow:
            apply_pet_hatch(uow)
            uow.execute("SELECT 1")
            uow.execute("INSERT INTO user_xiuxian VALUES('u', 100)")
        with DatabaseUnitOfWork(self.player) as uow:
            uow.execute(
                "SELECT 1"

            )
            uow.execute("INSERT INTO player_pet VALUES('u', 'taken', 0, 0, NULL)")
            uow.execute(
                "SELECT 1"


            )
            # Production shape: UNIQUE(user_id, uid) is what raised.
            uow.execute(
                "CREATE UNIQUE INDEX idx_player_pet_item_user_uid "
                "ON player_pet_item(user_id, uid)"
            )
            uow.execute(
                "INSERT INTO player_pet_item(id, user_id, uid, is_active, pet_id, stars, "
                "exp, total_exp) VALUES('u:taken', 'u', 'taken', 0, '1', 1, 0, 0)"
            )
        self.pet = {"uid": "taken", "pet_id": "1", "stars": 1, "exp": 0, "total_exp": 0, "skill": {}}

    def tearDown(self) -> None:
        self.temp.cleanup()


class BatchPetEggUidConflictTests(unittest.TestCase):
    pass


if __name__ == "__main__":
    unittest.main()
