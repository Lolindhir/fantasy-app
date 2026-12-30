"""team-range-v2 (ADR-132): certain bye, debut prior of rookies, pregame context; v1 unchanged."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from derived_data_lib.historical_pregame import historical_team_projection  # noqa: E402
from derived_data_lib.models.team_range import v1, v2  # noqa: E402
from derived_data_lib.rookie_debut_prior import debut_priors  # noqa: E402

AVAILABLE = {"Status": "available", "Points": 10.0, "PredictionRange": {"Level": 0.9, "Lower": 2.0, "Upper": 18.0}}
INSUFFICIENT = {"Status": "insufficient-history"}


def _projection_of(model, starters, projections):
    return model.build_team_projection(1, starters, projections)


def _starter(**kw):
    return {"final": False, "points": None, "bye": False, **kw}


class TeamRangeV2Tests(unittest.TestCase):
    def test_prior_makes_unavailable_team_available(self):
        starters = {"a": _starter(), "b": _starter(prior={"Points": 6.0, "Sigma": 4.0})}
        projections = {"a": AVAILABLE, "b": INSUFFICIENT}
        self.assertNotEqual("available", _projection_of(v1, starters, projections)["State"])
        result = _projection_of(v2, starters, projections)
        self.assertEqual("available", result["State"])
        self.assertEqual(["b"], result["PriorStarterPlayerIDs"])
        self.assertAlmostEqual(16.0, result["PregameProjectedScore"], 3)

    def test_no_prior_stays_unknown(self):
        result = _projection_of(v2, {"a": _starter(), "b": _starter()}, {"a": AVAILABLE, "b": INSUFFICIENT})
        self.assertNotEqual("available", result["State"])

    def test_bye_is_certain_zero(self):
        result = _projection_of(v2, {"a": _starter(), "k": _starter(bye=True)}, {"a": AVAILABLE})
        self.assertEqual("available", result["State"])
        self.assertAlmostEqual(10.0, result["PregameProjectedScore"], 3)

    def test_invalid_prior_is_ignored(self):
        result = _projection_of(v2, {"b": _starter(prior={"Points": float("nan"), "Sigma": 1.0})}, {"b": INSUFFICIENT})
        self.assertNotEqual("available", result["State"])


class HistoricalContextTests(unittest.TestCase):
    TEAM = {"FantasyTeamID": 1, "Players": [
        {"PlayerID": "p1", "CanonicalPlayerID": "c1", "IsStarter": True},
        {"PlayerID": "p2", "CanonicalPlayerID": "c2", "IsStarter": True},
        {"PlayerID": "p3", "CanonicalPlayerID": "c3", "IsStarter": True},
    ]}
    IDENTITY = {
        "ByPlayer": {"p1": {"CanonicalPlayerID": "c1", "TeamAbbr": "AAA", "Position": "QB"},
                     "p2": {"CanonicalPlayerID": "c2", "TeamAbbr": "BBB", "Position": "RB"},
                     "p3": {"CanonicalPlayerID": "c3", "TeamAbbr": "CCC", "Position": "K"}},
        "ByCanonical": {"c1": {"CanonicalPlayerID": "c1", "TeamAbbr": "AAA", "Position": "QB"},
                        "c2": {"CanonicalPlayerID": "c2", "TeamAbbr": "BBB", "Position": "RB"},
                        "c3": {"CanonicalPlayerID": "c3", "TeamAbbr": "CCC", "Position": "K"}},
    }
    PROJ = {"c1": AVAILABLE, "c2": INSUFFICIENT, "c3": AVAILABLE}
    CONTEXT = {"ByeTeams": {"CCC"}, "RookiePriors": {"RB": {"Points": 5.0, "Sigma": 3.0, "Games": 25}}}

    def test_v2_uses_context(self):
        result = historical_team_projection(self.TEAM, self.IDENTITY, self.PROJ, v2, self.CONTEXT)
        self.assertEqual("available", result["State"])

    def test_v1_ignores_context(self):
        with_ctx = historical_team_projection(self.TEAM, self.IDENTITY, self.PROJ, v1, self.CONTEXT)
        without = historical_team_projection(self.TEAM, self.IDENTITY, self.PROJ, v1)
        self.assertEqual(without, with_ctx)
        self.assertNotEqual("available", with_ctx["State"])

    def test_missing_prior_position_stays_unknown(self):
        context = {"ByeTeams": {"CCC"}, "RookiePriors": {}}
        result = historical_team_projection(self.TEAM, self.IDENTITY, self.PROJ, v2, context)
        self.assertNotEqual("available", result["State"])


class DebutPriorTests(unittest.TestCase):
    @staticmethod
    def _obs(count, season=2021, pos="QB"):
        rows = [{"Season": 2020, "Week": 1, "CanonicalPlayerID": "vet", "Position": pos, "FantasyPoints": 99}]
        rows += [{"Season": season, "Week": 1 + i % 3, "CanonicalPlayerID": f"r{i}", "Position": pos, "FantasyPoints": float(i)}
                 for i in range(count)]
        return rows

    def test_prior_from_earlier_debuts_only(self):
        priors = debut_priors(self._obs(30), 2022, 1, 20)
        self.assertEqual(30, priors["QB"]["Games"])
        self.assertAlmostEqual(14.5, priors["QB"]["Points"], 3)

    def test_too_few_games_no_prior(self):
        self.assertEqual({}, debut_priors(self._obs(10), 2022, 1, 20))

    def test_no_future_games_and_veterans_excluded(self):
        self.assertEqual({}, debut_priors(self._obs(30), 2021, 1, 20))
        self.assertNotIn(99.0, [p["Points"] for p in debut_priors(self._obs(30), 2022, 1, 20).values()])

    def test_repeat_games_do_not_count_as_debut(self):
        rows = self._obs(25)
        rows += [{"Season": 2021, "Week": 5, "CanonicalPlayerID": "r0", "Position": "QB", "FantasyPoints": 500.0}]
        self.assertEqual(25, debut_priors(rows, 2022, 1, 20)["QB"]["Games"])


if __name__ == "__main__":
    unittest.main()
