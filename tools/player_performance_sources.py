"""Read-only canonical source adapter for the internal PlayerPerformance candidate.

Explicit profile season and NFL season are separate dimensions. No PlayerValuation
population, salary model or app-generated data is read. Scratch output only.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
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
from derived_data_lib.player_performance import relevant_game, schedule_window_counts
from derived_data_lib.player_performance_evidence import qualify_week
from derived_data_lib.player_performance_product import (
    Identity, PlayerWeek, POSITIONS, Reader, read_view, season_files, week_bytes, _read_index, _decode_week, _hash,
)
from historical_fantasy_scoring import read_json
from nfl_source_data_lib.identity_redirect import cached_redirect_map, load_redirect_map, resolve_payload
from nfl_source_data_lib.common import current_source_season
from player_week_fantasy import scoring_settings_fingerprint
from nfl_player_availability_materialize import pfr_tokens
from derived_data_lib.nfl_player_availability import neighbor_position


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


def punter_listed(rosters, positions, availability=None, prior_rosters=()):
    """IDs listed exactly as P that no same-week evidence resolved: by this week's roster, or in a bye week by the
    directly preceding roster of the same team."""
    listed = {pid for pid, found in _positions(rosters).items() if found == {"P"} and pid not in positions}
    for pid, av in (availability or {}).items():
        if pid in positions or pid in listed or (av.get("Participation") or {}).get("Evidence") != "bye":
            continue
        rows = {str(r.get("Position")).upper() for r in prior_rosters
                if r.get("CanonicalPlayerID") == pid and r.get("Team") == av.get("Team") and r.get("Position")}
        if rows == {"P"}:
            listed.add(pid)
    return listed


def neighbor_kickers(positions_by_week, listed_by_week):
    """Listed punters without same-week evidence take the position of the nearest resolved week before and
    after (neighbor_position); only K is adopted. Returns {week: {id: "K"}}."""
    found = {}
    for week, listed in listed_by_week.items():
        for pid in listed:
            evidence = {w: {pos[pid]} for w, pos in positions_by_week.items() if pid in pos}
            if neighbor_position(week, evidence) == "K":
                found.setdefault(week, {})[pid] = "K"
    return found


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
        if found == {"P"}:
            # A kicker listed as punter on the roster is a kicker when the stats
            # of the same week name him K.
            if sources[1].get(pid) == {"K"}:
                found = sources[1][pid]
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


def _read_partition(repo_root, dataset, season, week, *, required=False, redirects=None, state=None):
    path = routing.week_partition_read_path(repo_root, dataset, season, week)
    if not path.is_file():
        if required:
            raise FileNotFoundError(path)
        return [], None
    raw = path.read_bytes()
    original = json.loads(raw)
    if state is not None:
        state[dataset] = original.get("Finalized") is True
    doc = resolve_payload(original, redirects if redirects is not None else load_redirect_map(repo_root))
    if doc.get("Season") != season or doc.get("Week") != week or not isinstance(doc.get("Records"), list):
        raise ValueError(f"Canonical partition identity mismatch: {path}")
    # Frozen bytes may refer to retired aliases. The effective resolved
    # evidence must participate in the receipt even when raw bytes did not change.
    return doc["Records"], _semantic_hash({"Raw": _digest(raw), "Resolved": doc}) if doc != original else _digest(raw)


def _regular(records, field):
    return [r for r in records if r.get(field, "REG") == "REG"]


def _availability_projection(record):
    if record is None:
        return None
    return {"Team": record.get("Team"), "GameID": record.get("GameID"), "State": record.get("State"),
            "Played": record.get("Played"), "Roster": {"Status": (record.get("Roster") or {}).get("Status")},
            "Participation": {"Evidence": (record.get("Participation") or {}).get("Evidence")}}


def absence_witness(week, schedule, rosters, stats, snaps, fumbles, availability, positions,
                    *, partitions_present, snap_covered):
    """Prove absence only within a fully covered, source-final REG week.

    Missing or unresolved non-snap evidence fails closed. A snap identity gap
    is eligible for the existing PFR-token exclusion rule only when every
    unidentified row carries its PFR token. Observed but unmaterialized
    players are excluded, e.g. unsupported/conflicting positions.
    """
    games = [g for g in schedule.values() if g["Week"] == week]
    game_ids = {g["GameID"] for g in games}
    teams = {t for g in games for t in (g["HomeTeam"], g["AwayTeam"])}
    if (not partitions_present or not snap_covered or not games
            or not teams <= {r.get("Team") for r in rosters}
            or not game_ids <= {(r.get("Stats") or {}).get("game_id") for r in stats}
            or not game_ids <= {r.get("GameID") for r in snaps}
            or any(not r.get("CanonicalPlayerID") for r in (*rosters, *stats, *fumbles))):
        return None
    unresolved = [(r.get("SourceIDs") or {}).get("PFR") for r in snaps if not r.get("CanonicalPlayerID")]
    if any(not isinstance(t, str) or not t for t in unresolved):
        return None
    observed = {r["CanonicalPlayerID"] for r in (*rosters, *stats, *snaps, *fumbles)
                if r.get("CanonicalPlayerID")} | set(availability)
    return {"ExcludedIDs": sorted(observed - set(positions)),
            "UnresolvedPfrTokens": sorted(set(unresolved))}


def _qualified_rows(week, positions, availability, schedule, snap_covered, scored, ambiguous):
    """Encode the shared qualified evidence; no fallback to legacy salary rates."""
    rows = []
    counts = Counter()
    for pid, position in sorted(positions.items()):
        av = availability.get(pid)
        evidence = qualify_week(week, True, scored.get(pid), av, schedule, snap_covered, pid in ambiguous,
                                include_touchdown_points=True)
        if evidence.opportunity is False and (relevant_game(position, evidence) is True or evidence.nfl_played is True):
            # Contradictory inputs must not invalidate unrelated players.
            evidence = qualify_week(week, False, None, None, schedule, snap_covered)
        reason = ("ambiguous-scoring" if pid in ambiguous else "contradictory-evidence" if not evidence.final
                  else "missing-availability" if av is None else
                  "partial-evidence" if any(v is None for v in (evidence.points, evidence.nfl_played,
                         evidence.opportunity, relevant_game(position, evidence)))
                  else "zero-stat-participation" if (scored.get(pid) or {}).get("zero_stat_game_id") else "qualified")
        counts[reason] += 1
        rows.append(PlayerWeek(pid, position, evidence, reason,
                               (av.get("Team") or None) if av else None, (av.get("GameID") or None) if av else None))
    return rows, counts


# Explicit version plus implementation receipts: a changed scorer/qualification
# cannot silently reuse previously scored weekly evidence even if inputs match.
EVIDENCE_REVISION = 4


def evidence_revision() -> str:
    root = Path(__file__).resolve().parent
    paths = ("player_performance_sources.py", "players_league_scoring.py", "historical_fantasy_scoring.py",
             "derived_data_lib/player_performance_evidence.py", "derived_data_lib/fantasy_participation.py",
             "derived_data_lib/player_performance.py", "derived_data_lib/player_performance_product.py",
             "nfl_source_data_lib/identity_redirect.py", "identity_resolver.py",
             "nfl_player_availability_materialize.py", "nfl_source_data_lib/common.py")
    return _semantic_hash({"Version": EVIDENCE_REVISION,
                           "Implementation": {p: _digest((root / p).read_bytes()) for p in paths}})


@dataclass(frozen=True)
class SeasonInputs:
    identity: Identity
    last: int
    end: int
    settings: dict
    schedule: dict
    availability: dict
    snap_covered: set
    positions: dict
    duplicate_stats: dict
    source_hashes: dict
    counts: Counter
    absence: dict = field(default_factory=dict)
    pfr: dict = field(default_factory=dict)

    @property
    def revision(self) -> str:
        return _semantic_hash({"Identity": self.identity.header(), "Last": self.last, "End": self.end,
                              "WeekSourceHashes": self.source_hashes, "Revision": EVIDENCE_REVISION,
                              "PfrTokens": self.pfr,
                              "SeasonWindowTeamGames": [schedule_window_counts(list(self.schedule.values()), cut)
                                                        for cut in range(self.end + 1)]})


@dataclass(frozen=True)
class CandidateSeason:
    identity: Identity
    through_week: int
    last_regular_week: int
    files: dict[str, bytes]
    coverage: dict[str, int]
    revision: str
    scored_weeks: tuple[int, ...]


def collect_inputs(repo_root: Path, league_id: str, profile_season: int, nfl_season: int,
                   *, availability_root: Path | None = None) -> SeasonInputs:
    """Read exact routed evidence; fingerprint only the accepted REG prefix."""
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
        return SeasonInputs(identity, last, 0, settings, schedule, {}, set(), {}, {}, {}, Counter())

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

    redirects = load_redirect_map(repo_root)
    if redirects != cached_redirect_map(repo_root):
        raise ValueError("Canonical identity redirect revision changed during candidate build")
    implementation = evidence_revision()
    positions, duplicate_stats, source_hashes, absence = {}, {}, {}, {}
    counts = Counter()
    prior_rosters = []
    historical = nfl_season < current_source_season(repo_root)
    raw, listed_by_week = {}, {}
    for week in sorted(final_prefix):
        state = {}
        rosters, rh = _read_partition(repo_root, routing.ROSTER_DATASET, nfl_season, week, redirects=redirects, state=state)
        stats, th = _read_partition(repo_root, routing.STATS_DATASET, nfl_season, week, required=True, redirects=redirects, state=state)
        snaps, sh = _read_partition(repo_root, routing.SNAP_DATASET, nfl_season, week, redirects=redirects, state=state)
        fumbles, fh = _read_partition(repo_root, routing.FUMBLE_DATASET, nfl_season, week, redirects=redirects, state=state)
        rosters, stats, snaps = (_regular(rosters, "GameType"), _regular(stats, "SeasonType"),
                                 _regular(snaps, "GameType"))
        positions[week], quality = week_positions(rosters, stats, snaps, avail[week], prior_rosters)
        counts.update(quality)
        listed_by_week[week] = punter_listed(rosters, positions[week], avail[week], prior_rosters)
        raw[week] = (rosters, rh, stats, th, snaps, sh, fumbles, fh, state, prior_rosters)
        prior_rosters = rosters
    # A roster-listed punter without game evidence in the week follows the weeks around it (before and after).
    kickers_by_week = neighbor_kickers(positions, listed_by_week)
    for week, found in kickers_by_week.items():
        positions[week].update(found)
        counts["neighbor-kicker"] += len(found)
    for week in sorted(final_prefix):
        rosters, rh, stats, th, snaps, sh, fumbles, fh, state, prior = raw[week]
        proof = absence_witness(week, schedule, rosters, stats, snaps, fumbles, avail[week], positions[week],
                                partitions_present=(all(h is not None for h in (rh, th, sh, fh))
                                                    and (not historical or len(state) == 4 and all(state.values()))),
                                snap_covered=week in snap_covered)
        absence[week] = proof
        counts["absence-proof" if proof is not None else "absence-unproven"] += 1
        duplicates = Counter(r["CanonicalPlayerID"] for r in stats if r.get("CanonicalPlayerID"))
        duplicate_stats[week] = {pid for pid, n in duplicates.items() if n > 1}
        # Only the preceding roster's team/position projection matters for a bye.
        bye_ids = {pid for pid, av in avail[week].items()
                   if av["Participation"]["Evidence"] == "bye"}
        previous = sorted({(str(r.get("CanonicalPlayerID")), str(r.get("Team")), str(r.get("Position")))
                           for r in prior if r.get("CanonicalPlayerID") in bye_ids})
        source_hashes[week] = _semantic_hash({
            "ScoringHash": identity.settings_hash, "NFLSeason": nfl_season, "Week": week,
            "EvidenceRevision": implementation,
            "Roster": rh, "Stats": th, "Snaps": sh, "Fumbles": fh,
            "PreviousRosterPosition": previous,
            "NeighborKickers": sorted(kickers_by_week.get(week, {})),
            "Availability": avail[week],
            "SnapCoverage": week in snap_covered, "Absence": proof, "Historical": historical,
            "Schedule": sorted((g for g in games if g["Week"] == week), key=lambda g: g["GameID"]),
            "Final": True,
        })

    # Identity tokens are not performance/position evidence and only support
    # a reader's exclusion of unidentified snap rows. No token lookup when no
    # such proof is needed. The index projection participates in season revision.
    tokens = {}
    if any(proof and proof["UnresolvedPfrTokens"] for proof in absence.values()):
        known = pfr_tokens(repo_root)
        observed = set().union(*(p.keys() for p in positions.values()))
        tokens = {pid: known[pid] for pid in sorted(observed) if known.get(pid)}
    return SeasonInputs(identity, last, end, settings, schedule, avail, snap_covered,
                        positions, duplicate_stats, source_hashes, counts, absence, tokens)


def reusable_weeks(derived_root: Path | None, inputs: SeasonInputs) -> dict[int, bytes]:
    """Reuse only strictly decoded, checksum-bound accepted source receipts.

    Never substitute a different hash, year, or stale week. A corrupt cache is
    an integrity error, not a reason to silently trust a previous snapshot.
    """
    if derived_root is None:
        return {}
    base = inputs.identity.path(derived_root)
    if not (base / "index.json").is_file():
        return {}
    # A recognized pre-fix V2 receipt is a planned full regeneration, not
    # a reusable cache. Refuse unknown revisions and regressed finality.
    raw_index = json.loads((base / "index.json").read_bytes())
    if isinstance(raw_index, dict) and ("ContractRevision" not in raw_index or
                                      type(raw_index.get("ContractRevision")) is int and raw_index["ContractRevision"] == 2):
        previous_identity = {k: v for k, v in inputs.identity.header().items() if k != "ContractRevision"}
        previous_fields = {"LastRegularWeek", "ThroughWeek", "Weeks", "Views"}
        if raw_index.get("ContractRevision") == 2:
            previous_identity["ContractRevision"] = 2
            previous_fields.add("SeasonWindowTeamGames")
        if (any(raw_index.get(k) != v for k, v in previous_identity.items()) or
                set(raw_index) != set(previous_identity) | previous_fields or
                type(raw_index.get("ThroughWeek")) is not int or
                not 0 <= raw_index["ThroughWeek"] <= inputs.end):
            raise ValueError("Invalid pre-fix V2 receipt or regressed finality")
        return {}
    index = _read_index(base, inputs.identity)
    if index["ThroughWeek"] > inputs.end:
        raise ValueError("Finality prefix regressed; explicit repair required")
    result = {}
    for entry in index["Weeks"]:
        week = entry["Week"]
        raw = (base / "weeks" / f"{week:02d}.json").read_bytes()
        if _hash(raw) != entry["Hash"]:
            raise ValueError("Cached weekly checksum mismatch")
        if len(_decode_week(inputs.identity, week, raw)) != entry["Rows"]:
            raise ValueError("Cached weekly row count mismatch")
        if json.loads(raw)["SourceHash"] == inputs.source_hashes[week]:
            result[week] = raw
    return result


def build_season(repo_root: Path, league_id: str, profile_season: int, nfl_season: int,
                 *, availability_root: Path | None = None, view_cutoffs: tuple[int, ...] = (),
                 reuse_root: Path | None = None) -> CandidateSeason:
    """Build changed weeks only; compact views always use the one aggregate core."""
    inputs = collect_inputs(repo_root, league_id, profile_season, nfl_season,
                            availability_root=availability_root)
    encoded = reusable_weeks(reuse_root, inputs)
    changed = set(inputs.source_hashes) - encoded.keys()
    counts = inputs.counts.copy()
    for week, raw in encoded.items():
        counts.update(row.reason for row in _decode_week(inputs.identity, week, raw).values())
    if changed:
        wanted = set().union(*(inputs.positions[w].keys() for w in changed))
        ambiguous = {}
        weekly, unsupported, _ = scoring.build_weekly_scores(
            repo_root, (nfl_season,), nfl_season, changed, wanted, inputs.settings, ambiguous,
            include_touchdown_points=True,
            zero_stat_participation_weeks={(nfl_season, w) for w in changed
                                           if inputs.absence.get(w) is not None})
        if unsupported:
            raise ValueError(f"Unsupported candidate scoring: {unsupported}")
        for week in sorted(changed):
            scored = {pid: weeks[week] for pid, weeks in weekly[nfl_season].items() if week in weeks}
            ambiguous_week = inputs.duplicate_stats[week] | {pid for pid, value in ambiguous.items()
                                                             if (nfl_season, week) in value}
            rows, quality = _qualified_rows(week, inputs.positions[week], inputs.availability[week], inputs.schedule,
                                            week in inputs.snap_covered, scored, ambiguous_week)
            counts.update(quality)
            encoded[week] = week_bytes(inputs.identity, week, rows, inputs.source_hashes[week], inputs.absence.get(week))
    return CandidateSeason(inputs.identity, inputs.end, inputs.last,
                           season_files(inputs.identity, encoded, last_regular_week=inputs.last,
                                        view_cutoffs=view_cutoffs,
                                        schedule_counts={cut: schedule_window_counts(list(inputs.schedule.values()), cut)
                                                         for cut in range(inputs.end + 1)}, pfr_tokens=inputs.pfr),
                           dict(sorted(counts.items())), inputs.revision, tuple(sorted(changed)))


def verify_revision(repo_root: Path, candidate: CandidateSeason, profile_season: int,
                    availability_root: Path | None = None) -> None:
    inputs = collect_inputs(repo_root, candidate.identity.league_id, profile_season,
                            candidate.identity.nfl_season, availability_root=availability_root)
    if inputs.revision != candidate.revision:
        raise ValueError("PlayerPerformance source revision changed during build")


def write_scratch(repo_root: Path, out_root: Path, candidate: CandidateSeason) -> dict:
    """Materialize one candidate into an explicitly isolated scratch root.

    Not a production writer; index last and atomic replacement per file. A
    concurrent reader of a changed shard with an old index fails its checksum.
    No deletion/pruning: refuse stale extra partitions and require a fresh root.
    """
    repo, out = repo_root.resolve(), out_root.resolve()
    if out == repo or repo in out.parents or out in repo.parents:
        raise ValueError("Scratch root must be separate from the repository")
    return write_candidate(out, candidate)


def validate_target(out: Path, candidate: CandidateSeason) -> Path:
    base = candidate.identity.path(out)
    if base.resolve() != base:
        raise ValueError("Symlink in scratch output path")
    paths = list(base.rglob("*"))
    if any(p.is_symlink() for p in paths):
        raise ValueError("Symlink in existing candidate artifact")
    existing = {p.relative_to(base).as_posix() for p in paths if p.is_file()}
    if existing - candidate.files.keys():
        raise ValueError("Unexpected existing candidate files; use a fresh scratch root")
    if any((base / name).resolve() != base / name for name in candidate.files):
        raise ValueError("Symlink in scratch partition path")
    return base


def write_candidate(out: Path, candidate: CandidateSeason) -> dict:
    """Low-level bounded writer; caller must preflight all candidates before publication."""
    base = validate_target(out, candidate)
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
            "ScoredWeeks": list(candidate.scored_weeks),
            "ViewBytes": len(candidate.files["views.json"]),
            "ViewRows": {str(v["ThroughWeek"]): len(v["Rows"]) for v in views},
            "UnavailableCutoffs": index["Views"]["UnavailableCutoffs"]}


