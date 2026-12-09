from __future__ import annotations

from pathlib import Path
from tests import mysql_client
import tempfile
import unittest

from scripts.mixed_rank_bulk_probe import measure_rank_generation_cost


class MixedRankBulkProbeTests(unittest.TestCase):

    def test_probe_rejects_unbounded_parameters_before_opening_database(self):
        for kwargs in ({"rows": 4097}, {"repeats": 4}, {"rows": 0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                measure_rank_generation_cost(Path("not-created.db"), **kwargs)


if __name__ == "__main__":
    unittest.main()
