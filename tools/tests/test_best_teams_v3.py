"""best-team-v3 (Issue #1919 P3, ADR-129): the all-time MostAppearances ranking is a product field over the complete aggregation of all positions."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "tests"))

from derived_data_lib.best_teams import compute, compute_history  # noqa: E402
from derived_data_lib.models import registry  # noqa: E402
from derived_data_lib.models.best_team import v2, v3  # noqa: E402
import test_best_teams_v2 as base  # noqa: E402


class V3Rules(unittest.TestCase):
    def test_v3_is_v2_plus_the_ranking(self) -> None:
        self.assertIs(registry.get_model("best-team-v3", selection=registry.SELECTABLE), v3)
        for name in ("APPEARANCE_PHASE", "WEEK_METRIC", "ALL_TIME_MIN_PLACES", "quantize"):
            self.assertEqual(getattr(v2, name), getattr(v3, name), name)
        self.assertEqual(dict(v2.PARAMS), {k: v for k, v in v3.PARAMS.items() if k != "MostAppearances"})

    def seasons(self, model: str):
        out = {}
        for season, rows in ((2030, base.ROWS), (2031, [base.row("qbA", "QB", 1, 20), base.row("qbC", "QB", 2, 50, "r2"), base.row("rbC", "RB", 1, 3), base.row("rbC", "RB", 2, 3)])):
            doc = compute(canonical_league_id=base.LEAGUE, season=season, model_id=model, source={**base.source(rows), "Season": season},
                          source_digest="sha256:x", slots=base.SLOTS)
            out[season] = (doc, f"sha256:{season}")
        return out

    def test_ranking_covers_all_positions_with_competition_places(self) -> None:
        history = compute_history(canonical_league_id=base.LEAGUE, model_id="best-team-v3", seasons=self.seasons("best-team-v3"))
        ranking = history["MostAppearances"]
        everyone = {e["CanonicalPlayerID"]: e for entries in history["Positions"].values() for e in entries}
        keys = [(r["Appearances"], r["Points"]) for r in ranking]
        self.assertEqual(sorted(keys, reverse=True), keys)
        for row in ranking:
            self.assertEqual(everyone[row["CanonicalPlayerID"]]["Appearances"], row["Appearances"])
            self.assertEqual(1 + sum(1 for k in keys if k > (row["Appearances"], row["Points"])), row["Place"])
        self.assertTrue(all(r["Place"] <= v3.RANKING_DEPTH for r in ranking))

    def test_the_depth_is_a_model_parameter_not_a_cut_of_position_lists(self) -> None:
        saved = v3.RANKING_DEPTH
        try:
            v3.RANKING_DEPTH = 1
            history = compute_history(canonical_league_id=base.LEAGUE, model_id="best-team-v3", seasons=self.seasons("best-team-v3"))
        finally:
            v3.RANKING_DEPTH = saved
        self.assertEqual({1}, {r["Place"] for r in history["MostAppearances"]})

    def test_v2_history_has_no_ranking(self) -> None:
        history = compute_history(canonical_league_id=base.LEAGUE, model_id="best-team-v2", seasons=self.seasons("best-team-v2"))
        self.assertNotIn("MostAppearances", history)


if __name__ == "__main__":
    unittest.main()
