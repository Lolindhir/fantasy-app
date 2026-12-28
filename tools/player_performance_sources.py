"""Read-only canonical source adapter for the internal PlayerPerformance candidate.

Explicit profile season and NFL season are separate dimensions. No PlayerValuation
population, salary model or app-generated data is read. Scratch output only.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

import canonical_routing as routing
import players_league_scoring as scoring
from data_roots import data_derived_dir
from derived_data_lib.nfl_player_availability import (
    PRODUCT as AVAILABILITY_PRODUCT, PRODUCT_VERSION as AVAILABILITY_VERSION,
    verify_population_witness,
)
from derived_data_lib.player_performance import relevant_game
from derived_data_lib.player_performance_evidence import qualify_week
from derived_data_lib.player_performance_product import (
    Identity, PlayerWeek, POSITIONS, Reader, read_view, season_files, week_bytes,
)
from historical_fantasy_scoring import read_json
from player_week_fantasy import scoring_settings_fingerprint


def _digest(data: bytes) -> str:
    return "sha256:" + sha256(data).hexdigest()


def _semantic_hash(value) -> str:
    return _digest(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8"))


def _positions(records):
    positions = defaultdict(set)
    for record in records:
        pid, pos = record.get("CanonicalPlayerID"), record.get("Position")
        if pid and isinstance(pos, str) and pos:
            positions[pid].add(pos.upper())
    return positions


def week_positions(rosters, stats, snaps, availability, prior_rosters):
    """Same-week roster position first, then stats, then snaps.

    No latest/season roster fallback. Only explicit bye evidence may inherit a
    directly preceding roster position on the same team. Ambiguous positions
    are omitted rather than guessing; missing rows remain unknown to readers.
    """
    sources = [_positions(rows) for rows in (rosters, stats, snaps)]
    prior = defaultdict(set)
    for row in prior_rosters:
        if row.get("CanonicalPlayerID") and row.get("Team") and row.get("Position"):
            prior[(row["CanonicalPlayerID"], row["Team"])].add(row["Position"].upper())
    ids = set().union(*(s.keys() for s in sources), availability.keys())
    positions = {}
    counts = Counter()
    for pid in sorted(ids):
        found = next((s[pid] for s in sources if pid in s), None)
        if found is None:
            av = availability.get(pid) or {}
            if (av.get("Participation") or {}).get("Evidence") == "bye":
                found = prior.get((pid, av.get("Team")))
        if not found:
            counts["missing-position"] += 1
        elif len(found) != 1:
            counts["ambiguous-position"] += 1
        elif next(iter(found)) in POSITIONS:
            positions[pid] = next(iter(found))
    return positions, counts


def _read_partition(repo_root, dataset, season, week, *, required=False):
    path = routing.week_partition_read_path(repo_root, dataset, season, week)
    if not path.is_file():
        if required:
            raise FileNotFoundError(path)
        return [], None
    raw = path.read_bytes()
    doc = json.loads(raw)
    if doc.get("Season") != season or doc.get("Week") != week or not isinstance(doc.get("Records"), list):
        raise ValueError(f"Canonical partition identity mismatch: {path}")
    return doc["Records"], _digest(raw)


def _regular(records, field):
    return [r for r in records if r.get(field, "REG") == "REG"]


def _availability_projection(record):
    if record is None:
        return None
    return {"Team": record.get("Team"), "GameID": record.get("GameID"), "State": record.get("State"),
            "Played": record.get("Played"), "Roster": {"Status": (record.get("Roster") or {}).get("Status")},
            "Participation": {"Evidence": (record.get("Participation") or {}).get("Evidence")}}


def _qualified_rows(week, positions, availability, schedule, snap_covered, scored, ambiguous):
    """Encode the shared qualified evidence; no fallback to legacy salary rates."""
    rows = []
    counts = Counter()
    for pid, position in sorted(positions.items()):
        av = availability.get(pid)
        evidence = qualify_week(week, True, scored.get(pid), av, schedule, snap_covered, pid in ambiguous)
        if evidence.opportunity is False and (relevant_game(position, evidence) is True or evidence.nfl_played is True):
            # Contradictory inputs must not invalidate unrelated players.
            evidence = qualify_week(week, False, None, None, schedule, snap_covered)
        reason = ("ambiguous-scoring" if pid in ambiguous else "contradictory-evidence" if not evidence.final
                  else "missing-availability" if av is None else
                  "partial-evidence" if any(v is None for v in (evidence.points, evidence.nfl_played,
                         evidence.opportunity, relevant_game(position, evidence))) else "qualified")
        counts[reason] += 1
        rows.append(PlayerWeek(pid, position, evidence, reason,
                               (av.get("Team") or None) if av else None, (av.get("GameID") or None) if av else None))
    return rows, counts


@dataclass(frozen=True)
class CandidateSeason:
    identity: Identity
    through_week: int
    last_regular_week: int
    files: dict[str, bytes]
    coverage: dict[str, int]


def build_season(repo_root: Path, league_id: str, profile_season: int, nfl_season: int,
                 *, availability_root: Path | None = None,
                 view_cutoffs: tuple[int, ...] = ()) -> CandidateSeason:
    """Build deterministic in-memory partitions, using canonical scoring inputs.

    The availability input is the existing Shared Derived owner (or a restored
    equivalent explicitly supplied by the caller). No source repairs are done.
    Freshness against rebuilt availability and replay are separate PP3 gates.
    """
    settings = scoring.league_scoring_settings(repo_root, league_id, profile_season)
    identity = Identity(league_id, scoring_settings_fingerprint(settings), nfl_season)
    schedule_doc = read_json(routing.season_partition_path(repo_root, routing.SCHEDULE_DATASET, nfl_season))
    if schedule_doc.get("Season") != nfl_season:
        raise ValueError("Schedule season mismatch")
    games = [g for g in schedule_doc["Games"] if g.get("GameType") == "REG"]
    schedule = {g["GameID"]: g for g in games}
    if not games or len(schedule) != len(games):
        raise ValueError("Missing or duplicate regular schedule")
    last = max(g["Week"] for g in games)
    final_weeks = scoring.final_regular_weeks(repo_root, nfl_season)
    if not final_weeks <= set(range(1, last + 1)):
        raise ValueError("Finality outside regular season")
    end = next((w - 1 for w in range(1, last + 1) if w not in final_weeks), last)
    final_prefix = set(range(1, end + 1))
    if not final_prefix:
        return CandidateSeason(identity, 0, last, season_files(identity, {}, last_regular_week=last, view_cutoffs=view_cutoffs), {})

    availability_doc = read_json((availability_root or data_derived_dir(repo_root)) /
                                 AVAILABILITY_PRODUCT / f"{nfl_season}.json")
    if (availability_doc.get("Season") != nfl_season or availability_doc.get("Product") != AVAILABILITY_PRODUCT
            or availability_doc.get("ProductVersion") != AVAILABILITY_VERSION):
        raise ValueError("Availability identity or version mismatch")
    verify_population_witness(availability_doc)
    avail = defaultdict(dict)
    for record in availability_doc["Records"]:
        if record.get("GameType") == "REG" and record["Week"] in final_prefix:
            avail[record["Week"]][record["CanonicalPlayerID"]] = _availability_projection(record)
    snap_covered = {r["Week"] for r in availability_doc["Quality"]["WeekCoverage"]
                    if r["Games"] > 0 and r["Games"] == r["FinalGames"] == r["GamesWithSnapCounts"]}

    positions, duplicate_stats, source_hashes = {}, {}, {}
    counts = Counter()
    prior_rosters = []
    for week in sorted(final_prefix):
        rosters, rh = _read_partition(repo_root, routing.ROSTER_DATASET, nfl_season, week)
        stats, th = _read_partition(repo_root, routing.STATS_DATASET, nfl_season, week, required=True)
        snaps, sh = _read_partition(repo_root, routing.SNAP_DATASET, nfl_season, week)
        _, fh = _read_partition(repo_root, routing.FUMBLE_DATASET, nfl_season, week)
        rosters, stats, snaps = (_regular(rosters, "GameType"), _regular(stats, "SeasonType"),
                                 _regular(snaps, "GameType"))
        positions[week], quality = week_positions(rosters, stats, snaps, avail[week], prior_rosters)
        counts.update(quality)
        duplicates = Counter(r["CanonicalPlayerID"] for r in stats if r.get("CanonicalPlayerID"))
        duplicate_stats[week] = {pid for pid, n in duplicates.items() if n > 1}
        # Only the preceding roster's team/position projection matters for a bye.
        bye_ids = {pid for pid, av in avail[week].items()
                   if av["Participation"]["Evidence"] == "bye"}
        previous = sorted({(str(r.get("CanonicalPlayerID")), str(r.get("Team")), str(r.get("Position")))
                           for r in prior_rosters if r.get("CanonicalPlayerID") in bye_ids})
        source_hashes[week] = _semantic_hash({
            "ScoringHash": identity.settings_hash, "NFLSeason": nfl_season, "Week": week,
            "Roster": rh, "Stats": th, "Snaps": sh, "Fumbles": fh,
            "PreviousRosterPosition": previous, "Availability": avail[week],
            "SnapCoverage": week in snap_covered,
            "Schedule": sorted((g for g in games if g["Week"] == week), key=lambda g: g["GameID"]),
            "Final": True,
        })
        prior_rosters = rosters

    wanted = set().union(*(p.keys() for p in positions.values()))
    ambiguous = {}
    weekly, unsupported, _ = scoring.build_weekly_scores(
        repo_root, (nfl_season,), nfl_season, final_prefix, wanted, settings, ambiguous)
    if unsupported:
        raise ValueError(f"Unsupported candidate scoring: {unsupported}")
    encoded = {}
    for week in sorted(final_prefix):
        scored = {pid: weeks[week] for pid, weeks in weekly[nfl_season].items() if week in weeks}
        ambiguous_week = duplicate_stats[week] | {pid for pid, value in ambiguous.items()
                                                 if (nfl_season, week) in value}
        rows, quality = _qualified_rows(week, positions[week], avail[week], schedule,
                                        week in snap_covered, scored, ambiguous_week)
        counts.update(quality)
        encoded[week] = week_bytes(identity, week, rows, source_hashes[week])
    return CandidateSeason(identity, end, last, season_files(identity, encoded, last_regular_week=last, view_cutoffs=view_cutoffs),
                           dict(sorted(counts.items())))


def write_scratch(repo_root: Path, out_root: Path, candidate: CandidateSeason) -> dict:
    """Materialize one candidate into an explicitly isolated scratch root.

    Not a production writer; index last and atomic replacement per file. A
    concurrent reader of a changed shard with an old index fails its checksum.
    No deletion/pruning: refuse stale extra partitions and require a fresh root.
    """
    repo, out = repo_root.resolve(), out_root.resolve()
    if out == repo or repo in out.parents or out in repo.parents:
        raise ValueError("Scratch root must be separate from the repository")
    base = candidate.identity.path(out)
    if base.resolve() != base:
        raise ValueError("Symlink in scratch output path")
    existing = {p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()}
    if existing - candidate.files.keys():
        raise ValueError("Unexpected existing candidate files; use a fresh scratch root")
    if any((base / name).resolve() != base / name for name in candidate.files):
        raise ValueError("Symlink in scratch partition path")
    written = 0
    ordered = sorted(candidate.files, key=lambda name: (name == "index.json", name))
    for name in ordered:
        path = base / name
        raw = candidate.files[name]
        if path.is_file() and path.read_bytes() == raw:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            handle.write(raw)
            temporary = Path(handle.name)
        try:
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        written += 1
    Reader(out, candidate.identity, candidate.through_week)
    index = json.loads(candidate.files["index.json"])
    views = [read_view(out, candidate.identity, cut) for cut in index["Views"]["Cutoffs"]]
    return {"Written": written, "Unchanged": len(ordered) - written,
            "Bytes": sum(map(len, candidate.files.values())), "Coverage": candidate.coverage,
            "ThroughWeek": candidate.through_week,
            "ViewBytes": len(candidate.files["views.json"]),
            "ViewRows": {str(v["ThroughWeek"]): len(v["Rows"]) for v in views},
            "UnavailableCutoffs": index["Views"]["UnavailableCutoffs"]}

