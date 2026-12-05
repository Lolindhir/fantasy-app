"""Gate (Issue #1768, C1): Python readers of player-keyed NFL partitions resolve retired IDs.

Every non-test module that names a player-keyed partition family and reads JSON itself must
use the shared resolver (``resolve_loaded`` or a reader built on it). Modules that legitimately
need no resolution are listed with a reason, so a new reader cannot be added silently.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))

FAMILY = re.compile(r"weekly-rosters|player-stats|nfl/draft|nfl/combine|nfl/rosters|\"rosters\"")
RAW_READ = re.compile(r"json\.loads?\(|read_json\(")
RESOLVED = re.compile(
    r"resolve_loaded|from historical_fantasy_scoring import[^)]*\bread_json\b"
    r"|historical_fantasy_scoring\.read_json|import read_json"
)

# Modules without resolution need, with the reason.
EXEMPT = {
    "derived_data_lib/week_finality.py": "team/game level evidence, no player IDs",
    "derived_data_lib/decision_windows.py": "reads league rosters via provider mappings, not NFL partitions by CanonicalPlayerID",
    "source_data_readiness.py": "partition presence/shape audit, does not join players",
    "nfl_game_detail_preview.py": "read-only preview of published derived documents",
    "historical_derived_orchestrate.py": "reads context documents, no player rows",
    "nfl_pbp_team_metric_reconcile.py": "team-level metrics",
    "player_week_fantasy_refresh.py": "reads derived/App context objects, not NFL partitions",
    "ci_test_impact.py": "path literals only",
    "canonical_routing.py": "path literals only",
    "players_league_scoring_shadow.py": "uses historical_fantasy_scoring.read_json via import list",
    "historical_fantasy_scoring_parity.py": "uses historical_fantasy_scoring.read_json via import list",
    "historical_projection_backtest.py": "uses historical_fantasy_scoring.read_json via import list",
    "player_week_fantasy_materialize.py": "uses historical_fantasy_scoring.read_json via import list",
}


class RedirectReaderGate(unittest.TestCase):
    def test_partition_readers_use_shared_resolver_or_are_exempt(self):
        missing = []
        for path in sorted(TOOLS.rglob("*.py")):
            relative = path.relative_to(TOOLS).as_posix()
            if relative.startswith(("tests/", "nfl_source_data_lib/")) or relative in EXEMPT:
                continue
            text = path.read_text(encoding="utf-8")
            if FAMILY.search(text) and RAW_READ.search(text) and not RESOLVED.search(text):
                missing.append(relative)
        self.assertFalse(missing, f"Readers of player-keyed partitions without resolver: {missing}")

    def test_exemptions_exist(self):
        for relative in EXEMPT:
            self.assertTrue((TOOLS / relative).is_file(), relative)


if __name__ == "__main__":
    unittest.main()
