"""Fast tests of the player-id-bridge product (Issue #2021). Constructed data only."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from derived_data_lib import player_id_bridge as bridge_product  # noqa: E402
from derived_data_lib.player_week_fantasy_view import build_sleeper_keyed_view_from_bridge  # noqa: E402
from derived_data_lib.product_errors import PlayerIdBridgeError  # noqa: E402

LEAGUE = "league-x"


class PlayerIdBridgeProductTest(unittest.TestCase):
    def _write(self, root: Path, bridge: dict[str, str]) -> None:
        path = bridge_product.product_path(root, LEAGUE)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(bridge_product.serialize(bridge_product.build_document(bridge, {"Identities": "a", "SleeperPlayers": "b"})), encoding="utf-8")

    def test_round_trip_is_sorted_and_deterministic(self) -> None:
        document = bridge_product.build_document({"B": "2", "A": "1"}, {"Z": "z", "Y": "y"})
        self.assertEqual(list(document["Bridge"]), ["A", "B"])
        self.assertEqual(list(document["Inputs"]), ["Y", "Z"])
        self.assertEqual(bridge_product.serialize(document), bridge_product.serialize(document))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write(root, {"B": "2", "A": "1"})
            self.assertEqual(bridge_product.load_bridge(root, LEAGUE), {"A": "1", "B": "2"})

    def test_missing_product_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(PlayerIdBridgeError):
                bridge_product.load_bridge(Path(tmp), LEAGUE)

    def test_wrong_schema_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = bridge_product.product_path(root, LEAGUE)
            path.parent.mkdir(parents=True)
            path.write_text('{"Product":"other","SchemaVersion":1,"Bridge":{}}', encoding="utf-8")
            with self.assertRaises(PlayerIdBridgeError):
                bridge_product.load_bridge(root, LEAGUE)

    def test_view_builder_accepts_bridge(self) -> None:
        self.assertTrue(callable(build_sleeper_keyed_view_from_bridge))


if __name__ == "__main__":
    unittest.main()
