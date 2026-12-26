from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from nfl_source_data_lib import identity as identity_module  # noqa: E402
from ci_tier import deep_only  # noqa: E402
from nfl_source_data_lib.common import current_source_season, load_registry  # noqa: E402


class IdentitySeasonRolloverTests(unittest.TestCase):
    """Person-level decisions must survive the season change (Issue #1779 follow-up).

    The identity builder runs with the next observation season on the persisted
    state. A decision that is only valid for its own season would fail the first
    build of the new season; stale-mapping retirements are season-scoped by design.
    """

    @deep_only("two full real-source identity builds (about 9 minutes each)")
    def test_build_with_next_season_is_green_and_yields_identical_identities(self) -> None:
        datasets = {item.id: item for item in load_registry(ROOT) if item.materialize}
        season = current_source_season(ROOT)
        current = identity_module.build_identities(ROOT, datasets, season)[0]
        following = identity_module.build_identities(ROOT, datasets, season + 1)[0]
        self.assertEqual(current, following)


if __name__ == "__main__":
    unittest.main()
