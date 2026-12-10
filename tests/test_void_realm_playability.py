import unittest

from tests.void_realm_play import play


class PlayabilityTests(unittest.TestCase):
    def test_normal_routes_a_b_samples_cover_six_identities_and_branch_event_paths(self):
        outcomes, identities = [], set()
        for route in ("A", "B"):
            for index in range(12):
                run, moves, identity = play(f"normal-{index}", route)
                identities.add(identity)
                outcomes.append((route, identity, run.summary["result"], run.summary["counts"]["resolved"]))
                self.assertTrue(any(m["action"] == "branch" for m in moves))
        print("A/B normal play samples:", outcomes)
        self.assertEqual(len(identities), 6)
        for route in ("A", "B"):
            self.assertTrue(any(r == route and result == "clear" for r, _, result, _ in outcomes))

    def test_normal_three_rounds_without_injected_stats_or_rewards(self):
        outcomes = []
        for index in range(12):
            run, moves, identity = play(f"normal-{index}")
            outcomes.append((identity, run.summary["result"], run.summary["counts"]["resolved"], len(moves)))
        print("normal play samples:", outcomes)
        self.assertTrue(any(result == "clear" for _, result, _, _ in outcomes), outcomes)

