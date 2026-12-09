from copy import deepcopy
import hashlib
import json
from pathlib import Path
from tests import mysql_client
import tempfile
from types import SimpleNamespace
import unittest

from tests import mixed_player_projection_seed as fixture


class PlayerProjectionSeedTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.paths = SimpleNamespace(game_db=root / "xiuxian.db", player_db=root / "player.db")
        with mysql_client.connect(self.paths.game_db) as connection:
            connection.execute("SELECT 1")
            connection.executemany("INSERT INTO user_xiuxian VALUES(?,?,?)",
                                   ((index, str(1000 + index), index * 13) for index in range(1, 42)))
        with mysql_client.connect(self.paths.player_db) as connection:
            connection.execute("SELECT 1"
)
            connection.execute("SELECT 1")
            connection.execute("INSERT INTO avatar VALUES('1008','1008','1009','1009','old')")
            connection.execute("INSERT INTO title VALUES('1009','[]',NULL)")
        self.catalog = root / "\u4fee\u70bc\u7269\u54c1" / "\u79f0\u53f7.json"
        self.catalog.parent.mkdir()
        self.definitions = {"30001": {"name": "Beginner", "url": ""},
                            "30002": {"name": "Veteran", "url": ""}}
        self.catalog.write_text(json.dumps(self.definitions), encoding="utf-8")
        self.actors = ["1016", "1017"]

    def rows(self, database, query):
        with mysql_client.connect(database) as connection:
            return connection.execute(query).fetchall()


if __name__ == "__main__":
    unittest.main()
