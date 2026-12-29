"""awards-v8: published player honor rankings with a model-owned depth (Issue #1919 P3, ADR-129)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

from derived_data_lib.league_awards import history  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.awards import v7, v8  # noqa: E402


def honor(player: str, starter: int, roster: int, potm: int = 0) -> dict:
    return {"CanonicalPlayerID": player, "Counts": {"championship-ring-starter": starter, "championship-ring-roster": roster,
                                                    "player-of-the-season": potm}}


class V8SelectionsUnchanged(unittest.TestCase):
    def test_every_selection_is_the_v7_one(self) -> None:
        for name in ("compute", "select_manager_awards", "select_giant_slayer", "select_player_of_season", "select_rings", "select_position_awards"):
            self.assertIs(getattr(v7, name), getattr(v8, name), name)
        self.assertEqual(dict(v7.PARAMS), {k: v for k, v in v8.PARAMS.items() if k in v7.PARAMS})

    def test_registered_and_selectable(self) -> None:
        self.assertIs(registry.get_model("awards-v8", selection=registry.SELECTABLE), v8)


class HonorRankings(unittest.TestCase):
    def test_exact_places(self) -> None:
        rows = [honor("a", 1, 1), honor("b", 2, 0), honor("c", 1, 0), honor("d", 0, 0), honor("e", 0, 3)]
        ranked = history.honor_rankings(rows, "awards-v8")
        # rings = starter + roster: a=2, b=2, c=1, d=0 (dropped), e=3
        self.assertEqual([("e", 1), ("a", 2), ("b", 2), ("c", 4)], [(r["CanonicalPlayerID"], r["Place"]) for r in ranked["championship-rings"]])
        # starter rings only: b=2, a=1, c=1; players without a starter ring are not listed
        self.assertEqual([("b", 1), ("a", 2), ("c", 2)], [(r["CanonicalPlayerID"], r["Place"]) for r in ranked["starter-rings"]])
        self.assertEqual({"championship-ring-starter": 2}, ranked["starter-rings"][0]["Counts"])

    def test_aggregation_runs_over_all_rows_and_the_depth_is_the_model_parameter(self) -> None:
        depth = v8.PARAMS["RankingDepth"]
        rows = [honor(f"p{i:03d}", 1, 0) for i in range(depth * 3)] + [honor("zz", 5, 0)]
        ranked = history.honor_rankings(rows, "awards-v8")["championship-rings"]
        self.assertEqual("zz", ranked[0]["CanonicalPlayerID"])
        # all the tied players share place 2: the whole tie is listed, nothing is cut inside a place
        self.assertEqual(depth * 3, sum(1 for r in ranked if r["Place"] == 2))

    def test_models_without_rankings_publish_none(self) -> None:
        self.assertIsNone(history.honor_rankings([honor("a", 1, 0)], "awards-v7"))


if __name__ == "__main__":
    unittest.main()
