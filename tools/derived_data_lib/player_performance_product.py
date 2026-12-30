"""Versioned internal PlayerPerformance candidate format (#2065 PP3.1a).

Pure serialization and as-of reading; no source discovery, consumer cutover or
workflow publication. The parent derived root must be selected by the caller.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Mapping, Sequence

from .player_performance import (
    CONTRACT_VERSION, PerformanceFacts, WeekEvidence, Window, _validate, aggregate,
    relevant_game, touchdown_metrics, season_window_reference, rate, qualified_score,
)

PRODUCT = "player-performance"
# Internal V2 evidence/coverage bugfix receipt. Revision 2 is rebuild-only.
CONTRACT_REVISION = 3
POSITIONS = frozenset(("QB", "RB", "WR", "TE", "K"))


def _segment(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", value):
        raise ValueError("Invalid identity path segment")
    return value


def _digest(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
        raise ValueError("Invalid SHA256 identity")
    return value[7:]


def _hash(data: bytes) -> str:
    return "sha256:" + sha256(data).hexdigest()


def _json(data: dict) -> bytes:
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def _number(value, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("Invalid season or week")
    return value


def profile_directory(derived_root: Path, league_id: str) -> Path:
    return derived_root / PRODUCT / _segment(league_id) / f"v{CONTRACT_VERSION}"


@dataclass(frozen=True)
class Identity:
    league_id: str
    settings_hash: str
    nfl_season: int

    def __post_init__(self):
        _segment(self.league_id)
        _digest(self.settings_hash)
        _number(self.nfl_season, 1920, 9999)

    def path(self, derived_root: Path) -> Path:
        return profile_directory(derived_root, self.league_id) / _digest(self.settings_hash) / str(self.nfl_season)

    def header(self) -> dict:
        return {"Product": PRODUCT, "ContractVersion": CONTRACT_VERSION, "ContractRevision": CONTRACT_REVISION,
                "CanonicalLeagueID": self.league_id, "SettingsHash": self.settings_hash,
                "NFLSeason": self.nfl_season}


@dataclass(frozen=True)
class PlayerWeek:
    player_id: str
    position: str
    evidence: WeekEvidence
    reason: str
    team: str | None = None
    game_id: str | None = None

    def row(self) -> list:
        if not isinstance(self.player_id, str) or not self.player_id:
            raise ValueError("Missing canonical player identity")
        if self.position not in POSITIONS:
            raise ValueError("Unsupported weekly position")
        if not isinstance(self.reason, str) or not self.reason:
            raise ValueError("Missing evidence reason")
        if any(v is not None and (not isinstance(v, str) or not v)
               for v in (self.team, self.game_id)):
            raise ValueError("Invalid provenance")
        e = self.evidence
        _validate(e)
        if not e.final and any(v is not None for v in
                               (e.points, e.offense_snaps, e.kick_attempts, e.nfl_played, e.opportunity, e.touchdown_points)):
            raise ValueError("Non-final evidence must not expose values")
        played = relevant_game(self.position, e)
        if e.opportunity is False and (played is True or e.nfl_played is True):
            raise ValueError("Played game without opportunity")
        return [self.player_id, self.position, e.final, e.points, e.offense_snaps,
                e.kick_attempts, e.nfl_played, e.opportunity, played, self.reason,
                self.team, self.game_id, e.touchdown_points]


ROW_COLUMNS = ("CanonicalPlayerID", "Position", "EvidenceFinal", "Points", "OffenseSnaps",
               "KickAttempts", "NFLPlayed", "RosterOpportunity", "FantasyRelevant",
               "Reason", "Team", "GameID", "TouchdownPoints")


def _string_set(values) -> list[str]:
    if (not isinstance(values, list) or any(not isinstance(v, str) or not v for v in values)
            or values != sorted(set(values))):
        raise ValueError("Invalid absence witness identity/token set")
    return values


def _validate_absence(proof: dict | None, row_ids: set[str]) -> None:
    if proof is None:
        return
    if not isinstance(proof, dict) or set(proof) != {"ExcludedIDs", "UnresolvedPfrTokens"}:
        raise ValueError("Invalid absence witness")
    if row_ids.intersection(_string_set(proof["ExcludedIDs"])):
        raise ValueError("Absence exclusions overlap materialized evidence")
    _string_set(proof["UnresolvedPfrTokens"])


def _token_index(tokens: dict) -> dict:
    if not isinstance(tokens, dict) or any(not isinstance(pid, str) or not pid for pid in tokens):
        raise ValueError("Invalid PFR token index")
    for own in tokens.values():
        if not _string_set(own):
            raise ValueError("Empty PFR token index entry")
    return tokens


def _proven_absent(player_id: str, proof: dict | None, pfr_tokens: Mapping[str, list[str]]) -> bool:
    if proof is None or player_id in proof["ExcludedIDs"]:
        return False
    unresolved = proof["UnresolvedPfrTokens"]
    own = pfr_tokens.get(player_id)
    return not unresolved or bool(own and not set(own).intersection(unresolved))


def week_bytes(identity: Identity, week: int, rows: Sequence[PlayerWeek], source_hash: str,
               absence: dict | None = None) -> bytes:
    _number(week, 1, 25)
    _digest(source_hash)
    if any(row.evidence.week != week for row in rows):
        raise ValueError("Week mismatch")
    ordered = sorted(rows, key=lambda row: row.player_id)
    if len({r.player_id for r in ordered}) != len(ordered):
        raise ValueError("Duplicate player evidence")
    _validate_absence(absence, {r.player_id for r in ordered})
    return _json({**identity.header(), "Week": week, "SourceHash": source_hash,
                  "Columns": list(ROW_COLUMNS), "Rows": [r.row() for r in ordered], "Absence": absence})


def _decode_week(identity: Identity, week: int, raw: bytes) -> dict[str, PlayerWeek]:
    data = json.loads(raw)
    if not isinstance(data, dict) or any(data.get(k) != v for k, v in identity.header().items()):
        raise ValueError("Week identity mismatch")
    if type(data.get("Week")) is not int or data["Week"] != week or data.get("Columns") != list(ROW_COLUMNS):
        raise ValueError("Week or row contract mismatch")
    _digest(data.get("SourceHash"))
    if not isinstance(data.get("Rows"), list):
        raise ValueError("Missing rows")
    result = {}
    for values in data["Rows"]:
        if not isinstance(values, list) or len(values) != len(ROW_COLUMNS):
            raise ValueError("Invalid evidence row")
        pid, pos, final, points, snaps, kicks, nfl, opportunity, relevant, reason, team, game, td = values
        row = PlayerWeek(pid, pos, WeekEvidence(week, final, points, snaps, kicks, nfl, opportunity, td),
                         reason, team, game)
        normalized = row.row()
        if type(relevant) is not type(normalized[8]) or relevant != normalized[8]:
            raise ValueError("Fantasy relevance mismatch")
        if pid in result or (result and pid <= next(reversed(result))):
            raise ValueError("Duplicate or unordered player evidence")
        result[pid] = row
    if week_bytes(identity, week, list(result.values()), data["SourceHash"], data.get("Absence")) != raw:
        raise ValueError("Noncanonical week encoding")
    return result


# Public field names map to the central core's one split projection.
TOUCHDOWN_VIEW_FIELDS = (
    ("TouchdownPoints", "touchdown_points"),
    ("NonTouchdownPoints", "non_touchdown_points"),
    ("RelevantTouchdownPoints", "relevant_touchdown_points"),
    ("RelevantNonTouchdownPoints", "relevant_non_touchdown_points"),
    ("TouchdownPointsPerGame", "touchdown_points_per_game"),
    ("NonTouchdownPointsPerGame", "non_touchdown_points_per_game"),
    ("TouchdownPointsPerPotentialGame", "touchdown_points_per_potential_game"),
    ("NonTouchdownPointsPerPotentialGame", "non_touchdown_points_per_potential_game"),
    ("TouchdownPointsPerRosterOpportunityGame", "touchdown_points_per_roster_opportunity_game"),
    ("NonTouchdownPointsPerRosterOpportunityGame", "non_touchdown_points_per_roster_opportunity_game"),
    ("TouchdownPointShare", "touchdown_point_share"),
)
TD_COVERAGE_COLUMNS = ("UnknownTouchdownWeeks", "UnknownRelevantTouchdownWeeks")

VIEW_COLUMNS = ("CanonicalPlayerID", "Position", "Coverage", "KnownPoints",
                "KnownRelevantPoints", "TotalPoints", "RelevantPoints", "FantasyGames",
                "NFLGames", "RosterOpportunityGames", "MissingPointsWeeks",
                "UnknownFantasyWeeks", "UnknownNFLWeeks", "UnknownOpportunityWeeks",
                "NonRelevantScoringWeeks", "PointsPerGame", "PointsPerPotentialGame",
                "PerformanceScore", "SeasonWindowGames", "PointsPerSeasonWindowGame",
                "PointsPerRosterOpportunityGame") + tuple(name for name, _ in TOUCHDOWN_VIEW_FIELDS) + TD_COVERAGE_COLUMNS


def _facts(identity: Identity, through_week: int, last_regular_week: int, player_id: str,
           position: str, rows: Sequence[PlayerWeek], team_games: Mapping[str, int],
           absence: Mapping[int, dict | None] | None = None,
           pfr_tokens: Mapping[str, list[str]] | None = None, *, valuation: bool = False) -> PerformanceFacts:
    # Non-K positions use the same fantasy qualification predicate. Only a
    # valuation consumer may explicitly request this projection, not a position benchmark.
    if position not in POSITIONS or any(
            row.position != position and (not valuation or (row.position == "K") != (position == "K"))
            for row in rows):
        raise ValueError("Different or unsupported weekly position; explicit position policy required")
    # A season player may have rostered, non-rostered or unknown weeks. Only
    # accepted, as-of player evidence qualifies the season. A missing row stays
    # unknown; the last documented team is a schedule reference, not exposure.
    accepted = sorted((row for row in rows if row.evidence.final), key=lambda row: row.evidence.week)
    teams = [row.team for row in accepted if row.team in team_games]
    eligible = bool(teams or any(row.evidence.nfl_played is True or
                                relevant_game(position, row.evidence) is True for row in accepted))
    season_window_games = season_window_reference(team_games, through_week,
        career_eligible=True if eligible else None, reference_team=teams[-1] if teams else None)
    evidence = [row.evidence for row in rows]
    observed = {row.week for row in evidence}
    # Only an identity observed by this cutoff can use an absence witness.
    # No season eligibility, team or historical position is inferred from absence.
    if rows:
        evidence.extend(WeekEvidence(w, True, 0, 0, 0, False, False, 0)
                        for w in range(1, through_week + 1)
                        if w not in observed and _proven_absent(
                            player_id, (absence or {}).get(w), pfr_tokens or {}))
    return aggregate(Window(identity.league_id, identity.settings_hash, identity.nfl_season,
                            through_week, player_id, position, through_week == last_regular_week,
                            season_window_games), evidence)


def _view_rows(identity: Identity, weeks: Mapping[int, dict[str, PlayerWeek]], cut: int,
               last_regular_week: int, team_games: Mapping[str, int],
               absence: Mapping[int, dict | None], pfr_tokens: Mapping[str, list[str]]) -> list:
    by_player: dict[str, list[PlayerWeek]] = {}
    for week, players in weeks.items():
        if week <= cut:
            for pid, row in players.items():
                by_player.setdefault(pid, []).append(row)
    result = []
    for pid, rows in sorted(by_player.items()):
        positions = {row.position for row in rows}
        if len(positions) != 1:
            # There is no approved cross-position policy. Retain the identity,
            # expose ambiguity and keep the weekly evidence for later review.
            result.append([pid, None, "position-ambiguous"] + [None] * (len(VIEW_COLUMNS) - 3))
            continue
        position = next(iter(positions))
        f = _facts(identity, cut, last_regular_week, pid, position, rows, team_games, absence, pfr_tokens)
        split = f.touchdown_metrics
        result.append([pid, position, f.coverage, f.known_points, f.known_relevant_points,
                       f.total_points, f.relevant_points, f.fantasy_games, f.nfl_games,
                       f.roster_opportunity_games, f.missing_points_weeks, f.unknown_fantasy_weeks,
                       f.unknown_nfl_weeks, f.unknown_opportunity_weeks, f.non_relevant_scoring_weeks,
                       f.points_per_game, f.points_per_potential_game, f.performance_score,
                       f.season_window_games, f.points_per_season_window_game, f.points_per_roster_opportunity_game,
                       *[split[key] for _, key in TOUCHDOWN_VIEW_FIELDS],
                       f.unknown_touchdown_weeks, f.unknown_relevant_touchdown_weeks])
    return result


def season_files(identity: Identity, weeks: Mapping[int, bytes], *,
                 last_regular_week: int, view_cutoffs: Sequence[int] = (),
                 schedule_counts: Mapping[int, Mapping[str, int]] | None = None,
                 pfr_tokens: dict | None = None) -> dict[str, bytes]:
    """Build a deterministic complete set of files, to be staged by a future materializer.

    Only the contiguous source-final regular-season prefix may be published.
    Partial player evidence inside that prefix is not a missing partition.
    """
    _number(last_regular_week, 1, 25)
    if any(type(w) is not int for w in weeks):
        raise ValueError("Invalid week identity")
    ordered = sorted(weeks)
    if ordered != list(range(1, len(ordered) + 1)) or len(ordered) > last_regular_week:
        raise ValueError("Noncontiguous final week prefix")
    files = {}
    manifest = []
    decoded = {}
    absence = {}
    pfr_tokens = _token_index(pfr_tokens or {})
    for week in ordered:
        raw = weeks[week]
        rows = _decode_week(identity, week, raw)
        decoded[week] = rows
        absence[week] = json.loads(raw)["Absence"]
        path = f"weeks/{week:02d}.json"
        files[path] = raw
        manifest.append({"Week": week, "Hash": _hash(raw), "Rows": len(rows)})
    requested = {_number(cut, 0, 25) for cut in view_cutoffs}
    end = len(ordered)
    available = sorted({end} | {cut for cut in requested if cut <= end})
    if schedule_counts is None or set(schedule_counts) != set(range(end + 1)):
        raise ValueError("Missing exact season-window schedule counts")
    team_games = [dict(schedule_counts[cut]) for cut in range(end + 1)]
    _validate_schedule_counts(team_games, end)
    views = _json({**identity.header(), "Columns": list(VIEW_COLUMNS),
                   "Windows": [{"ThroughWeek": cut, "SeasonComplete": cut == last_regular_week,
                                "Rows": _view_rows(identity, decoded, cut, last_regular_week, team_games[cut],
                                                   absence, pfr_tokens)}
                               for cut in available]})
    files["views.json"] = views
    files["index.json"] = _json({**identity.header(), "LastRegularWeek": last_regular_week,
                                 "ThroughWeek": end, "Weeks": manifest, "SeasonWindowTeamGames": team_games,
                                 "PfrTokens": pfr_tokens,
                                 "Views": {"Hash": _hash(views), "Cutoffs": available,
                                           "UnavailableCutoffs": sorted(requested - set(available))}})
    return files


def _validate_schedule_counts(counts, end: int) -> None:
    if not isinstance(counts, list) or len(counts) != end + 1:
        raise ValueError("Invalid season-window schedule inventory")
    previous = None
    for cut, team_games in enumerate(counts):
        if not isinstance(team_games, dict) or not team_games or any(not isinstance(team, str) or not team or
                type(n) is not int or not 0 <= n <= cut for team, n in team_games.items()):
            raise ValueError("Invalid season-window schedule counts")
        if previous is not None and (team_games.keys() != previous.keys() or
                any(n - previous[t] not in (0, 1) for t, n in team_games.items())):
            raise ValueError("Noncontiguous season-window schedule counts")
        previous = team_games


def _read_index(base: Path, identity: Identity) -> dict:
    index_raw = (base / "index.json").read_bytes()
    index = json.loads(index_raw)
    if (not isinstance(index, dict) or type(index.get("ContractVersion")) is not int
            or type(index.get("ContractRevision")) is not int
            or any(index.get(k) != v for k, v in identity.header().items())):
        raise ValueError("Index identity mismatch")
    last = _number(index.get("LastRegularWeek"), 1, 25)
    end = _number(index.get("ThroughWeek"), 0, last)
    _validate_schedule_counts(index.get("SeasonWindowTeamGames"), end)
    _token_index(index.get("PfrTokens"))
    entries = index.get("Weeks")
    if not isinstance(entries, list) or len(entries) != end:
        raise ValueError("Invalid index week inventory")
    if (set(index) != set(identity.header()) | {"LastRegularWeek", "ThroughWeek", "Weeks", "Views", "SeasonWindowTeamGames", "PfrTokens"}
            or _json(index) != index_raw):
        raise ValueError("Noncanonical index encoding")
    for week, entry in enumerate(entries, 1):
        if (not isinstance(entry, dict) or type(entry.get("Week")) is not int
                or entry["Week"] != week or type(entry.get("Rows")) is not int or entry["Rows"] < 0
                or set(entry) != {"Week", "Hash", "Rows"}):
            raise ValueError("Invalid index week entry")
        _digest(entry.get("Hash"))
    views = index["Views"]
    if not isinstance(views, dict) or set(views) != {"Hash", "Cutoffs", "UnavailableCutoffs"}:
        raise ValueError("Invalid index view inventory")
    _digest(views["Hash"])
    for key, lower, upper in (("Cutoffs", 0, end), ("UnavailableCutoffs", end + 1, 25)):
        cuts = views[key]
        if not isinstance(cuts, list) or cuts != sorted({_number(cut, lower, upper) for cut in cuts}):
            raise ValueError("Invalid view cutoff inventory")
    if end not in views["Cutoffs"]:
        raise ValueError("Missing NFL-final view")
    return index


def _validate_touchdown_view(row: list, cut: int) -> None:
    """Check split semantics even when the compact reader does not open shards."""
    values = dict(zip(VIEW_COLUMNS, row))
    for numerator, count, total in (("TouchdownPoints", "UnknownTouchdownWeeks", "TotalPoints"),
                                    ("RelevantTouchdownPoints", "UnknownRelevantTouchdownWeeks", "RelevantPoints")):
        unknown = _number(values[count], 0, cut)
        value = values[numerator]
        if (value is None) != (unknown > 0) or (value is not None and values[total] is None):
            raise ValueError("Invalid touchdown numerator coverage")
    for field in ("TotalPoints", "RelevantPoints", *[name for name, _ in TOUCHDOWN_VIEW_FIELDS]):
        value = values[field]
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise ValueError("Invalid touchdown view number")
    for field in ("FantasyGames", "RosterOpportunityGames", "SeasonWindowGames"):
        if values[field] is not None:
            _number(values[field], 0, cut)
    actual = touchdown_metrics(values["TotalPoints"], values["RelevantPoints"], values["TouchdownPoints"],
                               values["RelevantTouchdownPoints"], values["FantasyGames"],
                               values["RosterOpportunityGames"], season_window=values["SeasonWindowGames"])
    if any(values[field] != actual[key] for field, key in TOUCHDOWN_VIEW_FIELDS):
        raise ValueError("Invalid touchdown view split")
    relevant = values["RelevantPoints"]
    window_rate = rate(relevant, values["SeasonWindowGames"])
    if (values["PointsPerPotentialGame"] != window_rate or values["PointsPerSeasonWindowGame"] != window_rate
            or values["PointsPerRosterOpportunityGame"] != rate(relevant, values["RosterOpportunityGames"])
            or values["PerformanceScore"] != qualified_score(relevant, values["FantasyGames"], values["SeasonWindowGames"])):
        raise ValueError("Invalid performance view denominator or score")


def read_view(derived_root: Path, identity: Identity, through_week: int) -> dict:
    """Read the exact compact materialized view; never substitute a different cutoff.

    This checks the index receipt and the view bundle without opening weekly
    shards. Freshness and physical shard integrity remain publication gates.
    For arbitrary nonmaterialized cutoffs use Reader, which validates shards.
    """
    base = identity.path(derived_root)
    index = _read_index(base, identity)
    _number(through_week, 0, index["ThroughWeek"])
    if through_week not in index["Views"]["Cutoffs"]:
        raise ValueError("View cutoff not materialized")
    raw = (base / "views.json").read_bytes()
    if _hash(raw) != index["Views"]["Hash"]:
        raise ValueError("View checksum mismatch")
    data = json.loads(raw)
    if (not isinstance(data, dict) or any(data.get(k) != v for k, v in identity.header().items())
            or set(data) != set(identity.header()) | {"Columns", "Windows"}
            or data["Columns"] != list(VIEW_COLUMNS) or not isinstance(data["Windows"], list)
            or _json(data) != raw):
        raise ValueError("Invalid view identity or schema")
    selected = None
    if len(data["Windows"]) != len(index["Views"]["Cutoffs"]):
        raise ValueError("Invalid view inventory")
    for cut, window in zip(index["Views"]["Cutoffs"], data["Windows"]):
        if (not isinstance(window, dict) or set(window) != {"ThroughWeek", "SeasonComplete", "Rows"}
                or type(window["ThroughWeek"]) is not int or window["ThroughWeek"] != cut
                or type(window["SeasonComplete"]) is not bool
                or window["SeasonComplete"] != (cut == index["LastRegularWeek"])
                or not isinstance(window["Rows"], list)):
            raise ValueError("Invalid view window")
        if cut != through_week:
            continue
        previous = ""
        for row in window["Rows"]:
            if (not isinstance(row, list) or len(row) != len(VIEW_COLUMNS)
                    or not isinstance(row[0], str) or row[0] <= previous):
                raise ValueError("Invalid view row identity")
            if row[2] == "position-ambiguous":
                if any(value is not None for value in [row[1], *row[3:]]):
                    raise ValueError("Ambiguous view must not expose metrics")
            elif row[1] not in POSITIONS or row[2] not in ("complete", "partial", "unavailable"):
                raise ValueError("Invalid view row position or coverage")
            else:
                _validate_touchdown_view(row, cut)
            previous = row[0]
        selected = window
    return {**identity.header(), "Columns": list(VIEW_COLUMNS), **selected}


class Reader:
    """Read exactly an explicitly selected league, scoring hash, NFL season and cutoff.

    The caller must resolve freshness and approved profile demand separately.
    An absent player row is unknown unless covered by the explicit absence witness. A missing or corrupt
    included shard is a broken product, not an absent player.
    """
    def __init__(self, derived_root: Path, identity: Identity, through_week: int):
        self.identity = identity
        base = identity.path(derived_root)
        index = _read_index(base, identity)
        last = index["LastRegularWeek"]
        _number(through_week, 0, index["ThroughWeek"])
        self.through_week = through_week
        self.team_games = index["SeasonWindowTeamGames"][through_week]
        self.last_regular_week = last
        self.season_complete = through_week == last
        self.weeks = {}
        self.absence = {}
        self.pfr_tokens = index["PfrTokens"]
        for week, entry in enumerate(index["Weeks"], 1):
            if week > through_week:
                continue
            raw = (base / "weeks" / f"{week:02d}.json").read_bytes()
            if _hash(raw) != entry["Hash"]:
                raise ValueError("Week checksum mismatch")
            rows = _decode_week(identity, week, raw)
            if len(rows) != entry["Rows"]:
                raise ValueError("Week row count mismatch")
            self.weeks[week] = rows
            self.absence[week] = json.loads(raw)["Absence"]

    def facts(self, player_id: str, position: str) -> PerformanceFacts:
        rows = [players[player_id] for players in self.weeks.values() if player_id in players]
        return _facts(self.identity, self.through_week, self.last_regular_week, player_id,
                      position, rows, self.team_games, self.absence, self.pfr_tokens)

    def valuation_facts(self, player_id: str, position: str) -> PerformanceFacts:
        """Explicit same-class projection, preserving positional ambiguity in normal views."""
        rows = [players[player_id] for players in self.weeks.values() if player_id in players]
        return _facts(self.identity, self.through_week, self.last_regular_week, player_id,
                      position, rows, self.team_games, self.absence, self.pfr_tokens, valuation=True)

    def absence_proven(self, player_id: str) -> bool:
        """Whole-window absence proof, distinct from career eligibility or a zero score.

        The caller must supply a verified canonical identity. A window with any
        observed row, unsupported/ambiguous evidence, or zero elapsed weeks is
        not an entirely absent window.
        """
        return bool(self.through_week and all(
            player_id not in self.weeks[w] and _proven_absent(
                player_id, self.absence.get(w), self.pfr_tokens)
            for w in range(1, self.through_week + 1)))
