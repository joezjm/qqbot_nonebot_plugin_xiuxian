from __future__ import annotations

from pathlib import Path
import unittest
from unittest.mock import patch

from scripts.check_full_refactor_progress import _parse_source, _retry_actions_include, _slice_status, _walk


class RefactorProgressTests(unittest.TestCase):
    def test_retry_action_check_requires_members_and_allows_additional_actions(self):
        source = 'self.retry_started_actions = frozenset({"new", "claim_sign", "claim_collect_phrase"})'
        self.assertTrue(_retry_actions_include(source, "claim_collect_phrase", "claim_sign"))
        self.assertFalse(_retry_actions_include(source, "claim_collect_phrase", "claim_point_shop_item"))
        self.assertFalse(_retry_actions_include('note = "claim_sign"', "claim_sign"))

    def test_progress_ast_cache_reuses_immutable_source_traversals(self) -> None:
        _parse_source.cache_clear()
        _walk.cache_clear()

        source = "value = 1\n"
        tree = _parse_source(source)
        self.assertIs(tree, _parse_source(source))
        self.assertIs(_walk(tree), _walk(tree))
        self.assertEqual(1, _parse_source.cache_info().misses)
        self.assertEqual(1, _parse_source.cache_info().hits)
        self.assertEqual(1, _walk.cache_info().misses)
        self.assertEqual(1, _walk.cache_info().hits)


if __name__ == "__main__":
    unittest.main()
