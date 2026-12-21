import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1]
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from external_source import cbs_sports_offense as module


def fixture(
    position: str,
    *,
    duplicate: bool = False,
    next_page: bool = False,
    source_position: str | None = None,
    negative_field: str | None = None,
    week_one: bool = False,
    first_source_position: str | None = None,
    first_id: int | None = None,
    id_offset: int = 0,
    row_count: int = 24,
) -> str:
    config = module.POSITIONS[position]
    row_position = source_position or position
    rows = []
    for index in range(row_count):
        player_id = 1000 + index + id_offset
        if index == 0 and first_id is not None:
            player_id = first_id
        current_position = first_source_position if index == 0 and first_source_position else row_position
        if duplicate and index == 1:
            player_id = 1000
        values = []
        for field in config["fields"]:
            if negative_field == field and index == 0:
                value = -1
            elif field == "games_played":
                value = 17
            elif field == "projected_fantasy_points":
                value = 170 - index
            elif field == "projected_fantasy_points_per_game":
                value = round((170 - index) / 17, 1)
            elif field == "passer_rating":
                value = 95.5
            else:
                value = max(0, 40 - index)
            values.append(value)
        rows.append(
            f'<tr><td><a href="/nfl/players/{player_id}/x/">P. {index}</a>'
            f'<a href="/nfl/players/{player_id}/x/">Player {index}</a> {current_position} DAL</td>'
            + ''.join(f'<td>{value}</td>' for value in values)
            + '</tr>'
        )
    next_link = '<a href="?page=2">Next Page</a>' if next_page else ''
    horizon = 'Week 1 Proj' if week_one else 'Rest of Season Proj'
    return (
        f'<html><body><h1>{horizon} Fantasy Football {config["label"]} Stats</h1>'
        f'<div>Non-PPR</div><table>{"".join(rows)}</table>{next_link}</body></html>'
    )


class CBSSportsOffenseTests(unittest.TestCase):
    def test_all_positions_parse(self):
        for position in module.POSITIONS:
            with self.subTest(position=position):
                rows, diagnostics = module.parse_projection_html(
                    fixture(position), position=position, season=2026
                )
                self.assertEqual(24, len(rows))
                self.assertEqual(position, rows[0]["position"])
                self.assertEqual(position, rows[0]["source_position"])
                self.assertEqual(1, rows[0]["Rank"])
                self.assertFalse(diagnostics["source_update_timestamp_available"])
                self.assertEqual("rest_of_season", diagnostics["projection_horizon"])

    def test_hybrid_pages_preserve_fullback_source_position(self):
        for position in ("RB", "TE"):
            with self.subTest(position=position):
                rows, _ = module.parse_projection_html(
                    fixture(position, source_position="FB"), position=position, season=2026
                )
                self.assertEqual(position, rows[0]["position"])
                self.assertEqual("FB", rows[0]["source_position"])
                self.assertEqual("DAL", rows[0]["team"])

    def test_signed_yardage_is_preserved_but_counts_remain_nonnegative(self):
        rows, _ = module.parse_projection_html(
            fixture("WR", negative_field="rush_yards"), position="WR", season=2026
        )
        first = next(row for row in rows if row["source_player_id"] == "1000")
        self.assertEqual(-1, first["rush_yards"])
        with self.assertRaisesRegex(module.ProjectionError, "Invalid CBS rush_attempts"):
            module.parse_projection_html(
                fixture("WR", negative_field="rush_attempts"), position="WR", season=2026
            )

    def test_position_contracts_have_distinct_source_routes_and_compatible_ranking_ids(self):
        urls = set()
        ranking_ids = set()
        for position in module.POSITIONS:
            with self.subTest(position=position):
                url = module.source_url(position, 2026)
                self.assertIn(
                    f"/stats/{position}/2026/restofseason/projections/nonppr/", url
                )
                self.assertEqual(
                    f"redraft-{position.lower()}-preseason", module.ranking_id(position)
                )
                urls.add(url)
                ranking_ids.add(module.ranking_id(position))
        self.assertEqual(len(module.POSITIONS), len(urls))
        self.assertEqual(len(module.POSITIONS), len(ranking_ids))

    def test_duplicate_and_pagination_fail_closed(self):
        with self.assertRaisesRegex(module.ProjectionError, "Duplicate"):
            module.parse_projection_html(
                fixture("QB", duplicate=True), position="QB", season=2026
            )
        with self.assertRaisesRegex(module.ProjectionError, "paginated"):
            module.parse_projection_html(
                fixture("RB", next_page=True), position="RB", season=2026
            )

    def test_wrong_position_identity_fails(self):
        with self.assertRaises(module.ProjectionError):
            module.parse_projection_html(fixture("WR"), position="TE", season=2026)

    def test_only_exact_cross_page_duplicate_is_reconciled(self):
        rb = fixture("RB", first_source_position="WR")
        wr = fixture("WR", id_offset=1000, first_id=1000)
        with self.assertRaisesRegex(module.ProjectionError, "Unexpected CBS source position"):
            module.parse_projection_html(rb, position="RB", season=2026)
        result = module.parse_projection_batch({"RB": rb, "WR": wr}, season=2026)
        rb_rows, rb_diagnostics = result["RB"]
        wr_rows, _ = result["WR"]
        self.assertEqual(23, len(rb_rows))
        self.assertEqual(24, len(wr_rows))
        self.assertEqual(24, rb_diagnostics["source_row_count"])
        self.assertEqual(2, rb_rows[0]["source_rank"])
        self.assertEqual(1, rb_rows[0]["Rank"])
        self.assertEqual("1000", wr_rows[0]["source_player_id"])
        self.assertEqual("WR", wr_rows[0]["position"])
        self.assertEqual([{"source_player_id": "1000", "source_position": "WR",
                           "excluded_page": "RB", "excluded_source_rank": 1,
                           "retained_page": "WR", "retained_source_rank": 1}],
                         rb_diagnostics["reconciled_cross_page_duplicates"])

    def test_single_off_position_row_is_quarantined_not_relabelled(self):
        rb = fixture("RB", first_source_position="WR", row_count=60)
        wr = fixture("WR", id_offset=1000)  # no row carries the RB-page player id
        result = module.parse_projection_batch({"RB": rb, "WR": wr}, season=2026)
        rows, diagnostics = result["RB"]
        self.assertEqual(59, len(rows))
        self.assertEqual(60, diagnostics["source_row_count"])
        self.assertEqual([], diagnostics["reconciled_cross_page_duplicates"])
        self.assertEqual(["1000"], [q["source_player_id"] for q in diagnostics["quarantined_rows"]])
        self.assertNotIn("1000", [r["source_player_id"] for r in rows])
        self.assertEqual([], result["WR"][1]["quarantined_rows"])

    def test_quarantine_is_bounded_by_page_share(self):
        rb = fixture("RB", first_source_position="WR", row_count=24).replace(" RB DAL", " WR DAL", 3)
        wr = fixture("WR", id_offset=1000)
        with self.assertRaisesRegex(module.ProjectionError, "Too many quarantined|Too few"):
            module.parse_projection_batch({"RB": rb, "WR": wr}, season=2026)

    def test_missing_conflicting_or_ambiguous_cross_page_evidence_fails_closed(self):
        rb = fixture("RB", first_source_position="WR")
        good_wr = fixture("WR", id_offset=1000, first_id=1000)
        cases = [
            ({"RB": rb}, "proper position page is not in"),
            ({"RB": rb, "WR": fixture("WR", id_offset=1000), "TE": fixture("TE", id_offset=3000, first_id=1000)}, "no unique proper-page duplicate"),
            ({"RB": rb, "WR": fixture("WR", id_offset=1000, first_id=1000, negative_field="rush_yards")}, "disagrees in"),
            ({"RB": rb, "WR": good_wr.replace("Player 0</a> WR DAL", "Other 0</a> WR DAL", 1)}, "disagrees in"),
            ({"RB": rb, "WR": good_wr, "TE": fixture("TE", id_offset=3000, first_id=1000)}, "Conflicting CBS cross-page identity"),
            ({"RB": fixture("RB", first_source_position="WR", row_count=20), "WR": good_wr}, "Too few CBS RB"),
            ({"RB": rb, "WR": fixture("WR", id_offset=1000, first_id=1000, next_page=True)}, "paginated"),
            ({"TE": fixture("TE", first_source_position="WR"), "WR": good_wr}, "incompatible field sets"),
        ]
        for pages, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(module.ProjectionError, error):
                module.parse_projection_batch(pages, season=2026)

    def test_valid_page_positions_cannot_contradict_one_provider_identity(self):
        rb = fixture("RB")
        wr = fixture("WR", id_offset=1000, first_id=1000)
        with self.assertRaisesRegex(module.ProjectionError, "Conflicting CBS cross-page identity"):
            module.parse_projection_batch({"RB": rb, "WR": wr}, season=2026)

    def test_legitimate_fullback_on_rb_and_te_pages_is_preserved(self):
        rb = fixture("RB", first_source_position="FB")
        te = fixture("TE", first_source_position="FB", id_offset=1000, first_id=1000)
        result = module.parse_projection_batch({"RB": rb, "TE": te}, season=2026)
        for position in ("RB", "TE"):
            rows, diagnostics = result[position]
            self.assertEqual(24, len(rows))
            self.assertEqual("1000", rows[0]["source_player_id"])
            self.assertEqual("FB", rows[0]["source_position"])
            self.assertEqual(position, rows[0]["position"])
            self.assertEqual([], diagnostics["reconciled_cross_page_duplicates"])
        for contradictory in (
            te.replace("Player 0</a> FB DAL", "Other 0</a> FB DAL", 1),
            te.replace("Player 0</a> FB DAL", "Player 0</a> FB BUF", 1),
        ):
            with self.assertRaisesRegex(module.ProjectionError, "Conflicting CBS cross-page identity"):
                module.parse_projection_batch({"RB": rb, "TE": contradictory}, season=2026)

    def test_conflicting_player_links_in_same_cell_fail_closed(self):
        html = fixture("RB").replace('/nfl/players/1000/x/">Player 0', '/nfl/players/9999/x/">Player 0', 1)
        with self.assertRaisesRegex(module.ProjectionError, "Conflicting CBS player links"):
            module.parse_projection_html(html, position="RB", season=2026)

    def test_full_batch_is_validated_before_any_local_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            good = {"QB": fixture("QB", id_offset=5000),
                    "RB": fixture("RB", first_source_position="WR"),
                    "WR": fixture("WR", id_offset=1000, first_id=1000)}
            def fetch(url):
                return good[url.split("/stats/")[1].split("/")[0]], {}
            base = ["cbs", "--repo-root", directory, "--season", "2026", "--positions", "QB,RB,WR"]
            with mock.patch.object(module, "fetch_html", side_effect=fetch):
                with mock.patch.object(sys, "argv", base):
                    self.assertEqual(0, module.main())
                before = {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}
                with mock.patch.object(sys, "argv", base + ["--dry-run"]):
                    self.assertEqual(0, module.main())
                self.assertEqual(before, {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()})
                good["WR"] = fixture("WR", id_offset=1000, negative_field="rush_yards", first_id=1000)
                with mock.patch.object(sys, "argv", base):
                    with self.assertRaisesRegex(module.ProjectionError, "disagrees in"):
                        module.main()
                self.assertEqual(before, {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()})

    def test_week_one_identity_fails_closed(self):
        for position in module.POSITIONS:
            with self.subTest(position=position):
                with self.assertRaisesRegex(
                    module.ProjectionError, "Unexpected CBS rest-of-season source identity"
                ):
                    module.parse_projection_html(
                        fixture(position, week_one=True), position=position, season=2026
                    )


class StorageLayoutTests(unittest.TestCase):
    def test_raw_is_in_provider_area_and_snapshots_in_market_area(self):
        import tempfile
        from datetime import datetime, timezone

        position = 'QB'
        html = fixture(position)
        rows, diagnostics = module.parse_projection_html(html, position=position, season=2026)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths, created = module.write_projection(
                repo_root=root, position=position, rows=rows, html=html,
                diagnostics=diagnostics, fetched_at=datetime(2026, 8, 8, tzinfo=timezone.utc),
                source_url_value=module.source_url(position, 2026), response_headers={},
                season=2026, skip_unchanged=True,
            )
            self.assertTrue(created)
            self.assertTrue((module.raw_root(root, position) / 'raw-latest.html').is_file())
            self.assertTrue((module.ranking_root(root, position) / 'latest.json').is_file())
            self.assertFalse((module.ranking_root(root, position) / 'raw-latest.html').exists())
            self.assertIn('data-source/market/projection/cbs-sports/redraft-qb-preseason', paths[1].as_posix())


if __name__ == "__main__":
    unittest.main()
