from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from .common import Dataset, canonical_player_id, clean, iter_csv, load_json
from .current_identity_adjudications import ReviewedDecisionDrift
from .identity_model import (
    ANCHOR_ID_KEYS,
    ATTACH_ID_KEYS,
    FF_ID_FIELDS,
    OPTIONAL_FF_TRANSFER_PROVIDERS,
    SLEEPER_PLAYERS_SOURCE,
    IdentityCandidate,
    ids_from_ff,
    ids_from_players,
)
import canonical_routing
from data_roots import DATA_SOURCE_ROOT
from provider_mapping_store import load_provider_mappings


_VALID_GSIS_PLAYER_ID = re.compile(r"^00-\d{7}$")
_FF_BIRTHDATE_CORRECTION_MIN_SHARED_ANCHORS = 4


def _player_birthdate_anchors(player_rows: list[dict[str, str]]) -> dict[tuple[str, str], set[str]]:
    anchors: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in player_rows:
        birth_date = clean(row.get("birth_date"))
        if not birth_date:
            continue
        for key, value in ids_from_players(row).items():
            if key in ANCHOR_ID_KEYS:
                anchors[(key, value)].add(birth_date)
    return anchors


def _corroborated_ff_birthdate_correction(
    ids: dict[str, str],
    birth_date: str | None,
    anchors: dict[tuple[str, str], set[str]],
) -> str | None:
    """Return the authoritative nflverse.players DOB for a strongly anchored crosswalk row.

    A current crosswalk DOB mismatch is still fail-closed by default. The only
    bounded exception is when at least four independent strong provider IDs in
    that same row each resolve to one identical nflverse.players birth date and no
    resolved strong anchor points anywhere else. Raw evidence is not mutated; this
    only normalizes the in-memory identity candidate used for reconciliation.
    """

    if not birth_date:
        return None

    resolved_birth_dates: set[str] = set()
    shared_anchor_count = 0
    for key in ANCHOR_ID_KEYS:
        value = ids.get(key)
        if not value:
            continue
        expected = anchors.get((key, value), set())
        if not expected:
            continue
        if len(expected) != 1:
            return None
        resolved_birth_dates.update(expected)
        shared_anchor_count += 1

    if (
        shared_anchor_count < _FF_BIRTHDATE_CORRECTION_MIN_SHARED_ANCHORS
        or len(resolved_birth_dates) != 1
    ):
        return None

    authoritative_birth_date = next(iter(resolved_birth_dates))
    if authoritative_birth_date == birth_date:
        return None
    return authoritative_birth_date


def _is_weak_only(ids: dict[str, str]) -> bool:
    if not ids:
        return False
    strong_or_attach = set(ANCHOR_ID_KEYS) | set(ATTACH_ID_KEYS)
    return not any(key in strong_or_attach for key in ids)


def _replay_signature(
    ids: dict[str, str],
    birth_date: str | None,
    position: str | None,
    name: str | None,
) -> tuple[tuple[tuple[str, str], ...], str, str, str] | None:
    """Return exact canonical-visible evidence for weak-only replay.

    This signature is never used to merge two current candidates. It only lets an
    unchanged weak-only current candidate reconnect to one canonical identity that
    this pipeline already materialized previously. Provider names remain
    non-authoritative: name participates only as an exact replay discriminator.
    """

    if not _is_weak_only(ids):
        return None
    return (
        tuple(sorted((key, value) for key, value in ids.items())),
        clean(birth_date) or "",
        clean(position) or "",
        (clean(name) or "").casefold(),
    )


def _existing_weak_replay_index(
    repo_root: Path,
) -> dict[tuple[tuple[tuple[str, str], ...], str, str, str], set[str]]:
    payload = load_json(canonical_routing.identities_path(repo_root, "players.json"), {}) or {}
    index: dict[tuple[tuple[tuple[str, str], ...], str, str, str], set[str]] = defaultdict(set)
    for row in payload.get("Players", []) or []:
        ids = {
            key: value
            for key, raw_value in (row.get("IDs") or {}).items()
            if (value := clean(raw_value))
        }
        signature = _replay_signature(
            ids,
            clean(row.get("BirthDate")),
            clean(row.get("Position")),
            clean(row.get("Name")),
        )
        internal_id = canonical_player_id(row)
        if signature is not None and internal_id:
            index[signature].add(internal_id)
    return index


def _replay_existing_weak_identity(
    replay_index: dict[tuple[tuple[tuple[str, str], ...], str, str, str], set[str]],
    ids: dict[str, str],
    birth_date: str | None,
    position: str | None,
    name: str | None,
) -> str | None:
    signature = _replay_signature(ids, birth_date, position, name)
    if signature is None:
        return None
    owners = sorted(replay_index.get(signature, set()))
    return owners[0] if len(owners) == 1 else None


def _persisted_player_stats_gsis_ids(dataset: Dataset) -> set[str]:
    """Return real GSIS player IDs observed in persisted nflverse player-stat raws.

    Historical player stats are authoritative evidence that a GSIS identity took
    part in an NFL game even when that retired player disappeared from today's
    nflverse players/ff-player-ids snapshots. Only the real ``00-#######`` GSIS
    namespace is accepted here; upstream sentinels such as ``0`` and synthetic
    ``XX-*`` values are deliberately excluded and must be handled explicitly.
    """

    if not dataset.is_season_partitioned:
        return set()
    pattern = dataset.raw_path.name.replace("{season}", "*")
    ids: set[str] = set()
    for path in sorted(dataset.raw_path.parent.glob(pattern)):
        if not path.is_file():
            continue
        for row in iter_csv(path):
            gsis = clean(row.get("player_id"))
            if gsis and _VALID_GSIS_PLAYER_ID.fullmatch(gsis):
                ids.add(gsis)
    return ids


def _historical_roster_position_group(position: str | None) -> str | None:
    """Broad role compatibility is a veto, never an identity link on its own."""
    value = (clean(position) or "").upper()
    groups = {
        "OL": {"OL", "C", "G", "T", "OT", "OG", "LT", "RT", "LG", "RG"},
        "DL": {"DL", "DE", "DT", "NT", "EDGE"},
        "DB": {"DB", "CB", "SAF", "S", "FS", "SS"},
        "LB": {"LB", "ILB", "OLB", "MLB"},
    }
    for group, members in groups.items():
        if value in members:
            return group
    return value or None


def historical_weekly_roster_identity_candidates(
    repo_root: Path,
    datasets: dict[str, Dataset],
    known_candidates: list[IdentityCandidate],
) -> list[IdentityCandidate]:
    """Restore roster-only GSIS and conservatively upgrade existing GSIS placeholders.

    Only a genuine GSIS token creates roster evidence. For an already-persisted
    person with nflverse's ESB-as-GSIS placeholder, we may attach the genuine
    token to their *existing* CanonicalPlayerID if that ESB is exclusive to one
    canonical person AND exactly one real GSIS across the persisted weekly raw.
    A matching current team and compatible position (or independently matching
    DOB) must corroborate it. A conflicting DOB is an unconditional veto.

    ESB overlaps with existing real-GSIS people are never auto-linked. Names
    cannot establish a match. Uncertain cases remain separate for audit.
    """
    dataset = datasets.get("nflverse.weekly-rosters")
    if dataset is None or not dataset.is_season_partitioned:
        return []

    known_gsis = {
        value
        for candidate in known_candidates
        if (value := candidate.ids.get("GSIS"))
    }
    existing = load_json(
        canonical_routing.identities_path(repo_root, "players.json"), {}
    ) or {}
    existing_players = existing.get("Players", []) or []
    roster_owned_gsis: set[str] = set()
    esb_owners: dict[str, set[str]] = defaultdict(set)
    placeholder_by_id: dict[str, dict[str, Any]] = {}
    for row in existing_players:
        internal_id = clean(row.get("CanonicalPlayerID"))
        ids = row.get("IDs") or {}
        gsis = clean(ids.get("GSIS"))
        esb = clean(ids.get("ESB"))
        if internal_id:
            if esb:
                esb_owners[esb].add(internal_id)
            for alias in (row.get("IDAliases") or {}).get("ESB") or []:
                if (value := clean(alias)):
                    esb_owners[value].add(internal_id)
            if esb and (gsis == esb and not _VALID_GSIS_PLAYER_ID.fullmatch(gsis)
                    and "nflverse.players" in (row.get("Sources") or [])
                    and not any(_VALID_GSIS_PLAYER_ID.fullmatch(str(alias))
                                for alias in (row.get("IDAliases") or {}).get("GSIS") or [])):
                placeholder_by_id[internal_id] = row
        if "nflverse.weekly-rosters" not in (row.get("Sources") or []):
            continue
        if gsis:
            roster_owned_gsis.add(gsis)
        for alias in (row.get("IDAliases") or {}).get("GSIS") or []:
            if (value := clean(alias)):
                roster_owned_gsis.add(value)

    pattern = dataset.raw_path.name.replace("{season}", "*")
    observed: set[str] = set()
    raw_esb_by_gsis: dict[str, set[str]] = defaultdict(set)
    gsis_by_esb: dict[str, set[str]] = defaultdict(set)
    profile_by_gsis: dict[str, set[tuple[str | None, str | None, str | None]]] = defaultdict(set)
    birth_dates_by_gsis: dict[str, set[str]] = defaultdict(set)
    roster_seasons_by_gsis: dict[str, set[int]] = defaultdict(set)
    for path in sorted(dataset.raw_path.parent.glob(pattern)):
        if not path.is_file():
            continue
        for row in iter_csv(path):
            gsis = clean(row.get("gsis_id"))
            if not gsis or not _VALID_GSIS_PLAYER_ID.fullmatch(gsis):
                continue
            observed.add(gsis)
            esb = clean(row.get("esb_id"))
            if not esb:
                continue
            raw_esb_by_gsis[gsis].add(esb)
            gsis_by_esb[esb].add(gsis)
            roster_seasons_by_gsis[gsis].add(
                int(clean(row.get("season")) or path.stem.rsplit("-", 1)[-1])
            )
            profile_by_gsis[gsis].add((
                clean(row.get("team")),
                _historical_roster_position_group(row.get("position"))
                or _historical_roster_position_group(row.get("depth_chart_position")),
                clean(row.get("depth_chart_position")),
            ))
            if (birth_date := clean(row.get("birth_date"))):
                birth_dates_by_gsis[gsis].add(birth_date)

    # An ESB may have a retired/season-scoped owner that is absent from active
    # canonical IDs. Never bridge a real roster GSIS across a conflicting
    # historical provider-ownership interval.
    prior_provider_mappings = load_provider_mappings(repo_root, {}) or {}
    historical_esb: dict[str, list[tuple[str, int, int]]] = defaultdict(list)
    for mapping in prior_provider_mappings.get("Mappings", []) or []:
        if mapping.get("Provider") != "ESB":
            continue
        token = clean(mapping.get("ExternalID"))
        internal_id = clean(mapping.get("CanonicalPlayerID"))
        if not token or not internal_id:
            continue
        first = int(mapping.get("FirstObservedSeason") or 0)
        last = int(mapping.get("LastObservedSeason") or first)
        historical_esb[token].append((internal_id, first, last))

    candidates: list[IdentityCandidate] = []
    for gsis in sorted(observed):
        if gsis in known_gsis and gsis not in roster_owned_gsis:
            continue
        existing_internal_id = None
        esbs = raw_esb_by_gsis.get(gsis, set())
        if gsis not in known_gsis and len(esbs) == 1:
            esb = next(iter(esbs))
            owners = esb_owners.get(esb, set())
            if len(owners) == 1 and gsis_by_esb.get(esb) == {gsis}:
                owner = next(iter(owners))
                seasons = roster_seasons_by_gsis.get(gsis, set())
                conflicting_historical_owner = any(
                    prior_id != owner and any(first <= year <= last for year in seasons)
                    for prior_id, first, last in historical_esb.get(esb, [])
                )
                placeholder = placeholder_by_id.get(owner)
                if placeholder is not None and not conflicting_historical_owner:
                    old_dob = clean(placeholder.get("BirthDate"))
                    raw_dobs = birth_dates_by_gsis.get(gsis, set())
                    dob_conflict = bool(old_dob and raw_dobs and raw_dobs != {old_dob})
                    dob_match = bool(old_dob and raw_dobs == {old_dob})
                    team = clean(placeholder.get("LatestTeam"))
                    position = _historical_roster_position_group(placeholder.get("Position"))
                    profile_match = bool(team and position and any(
                        team == raw_team and position == raw_position
                        for raw_team, raw_position, _ in profile_by_gsis.get(gsis, set())
                    ))
                    if not dob_conflict and (dob_match or profile_match):
                        existing_internal_id = owner

        candidates.append(
            IdentityCandidate(
                ids={"GSIS": gsis},
                name=None,
                first_name=None,
                last_name=None,
                birth_date=None,
                position=None,
                latest_team=None,
                source="nflverse.weekly-rosters",
                priority=40,
                existing_internal_id=existing_internal_id,
            )
        )
    return candidates


def _reviewed_birthdate_source_rows(
    player_rows: list[dict[str, str]],
    ff_rows: list[dict[str, str]],
    decision: dict[str, Any],
) -> tuple[int, int]:
    """Hard raw anchor/person guard, independent of DOB value correction."""
    dob = decision["ReviewedBirthDateCorrection"]
    provenance = decision["Provenance"]
    nfl = [i for i, row in enumerate(player_rows)
           if clean(row.get("gsis_id")) == dob["GSIS"]
           or clean(row.get("espn_id")) == dob["ESPN"]]
    ff = [i for i, row in enumerate(ff_rows)
          if clean(row.get("gsis_id")) == dob["GSIS"]
          or clean(row.get("espn_id")) == dob["ESPN"]
          or clean(row.get("mfl_id")) == dob["MFL"]]
    if len(nfl) != 1 or len(ff) != 1:
        raise ValueError(f"{provenance}: ambiguous or missing reviewed birthdate source rows")
    n, f = player_rows[nfl[0]], ff_rows[ff[0]]
    if (clean(n.get("gsis_id")) != dob["GSIS"]
            or clean(n.get("espn_id")) != dob["ESPN"]
            or clean(f.get("espn_id")) != dob["ESPN"]
            or clean(f.get("mfl_id")) != dob["MFL"]
            or clean(f.get("gsis_id")) not in (None, dob["GSIS"])
            or (dob["Source"] == "nflverse.ff-player-ids"
                and clean(f.get("gsis_id")) != dob["GSIS"])
            or clean(n.get("display_name")) != dob["Name"]
            or clean(f.get("name")) != dob["Name"]
            or clean(n.get("position")) != dob["Position"]
            or clean(f.get("position")) != dob["Position"]):
        raise ValueError(f"{provenance}: reviewed birthdate source anchors/person changed")
    return nfl[0], ff[0]


def validate_reviewed_birthdate_source_anchors(
    datasets: dict[str, Dataset], decisions: list[dict[str, Any]],
) -> None:
    """Check hard DOB raw anchor guards even if state drift precedes raw building.

    Only used before accepting a suspension. Do not normalize the inputs or
    classify missing/ambiguous raw anchors as a harmless DOB discrepancy.
    """
    reviewed = [decision for decision in decisions if decision.get("ReviewedBirthDateCorrection")]
    if not reviewed:
        return
    player_rows = list(iter_csv(datasets["nflverse.players"].raw_path))
    ff_rows = list(iter_csv(datasets["nflverse.ff-player-ids"].raw_path))
    for decision in reviewed:
        _reviewed_birthdate_source_rows(player_rows, ff_rows, decision)


def validate_reviewed_source_gsis_anchors(
    datasets: dict[str, Dataset], decisions: list[dict[str, Any]],
) -> None:
    """Hard raw crosswalk anchor guards, before FF quarantine or decision exclusion.

    Narrowly check exact reviewed FF bridge/suppression selectors and the
    missing-ESPN fallback. Do not repair rows or require optional ordinary
    provider claims to exist. Other source and final graph guards stay in
    the existing builder.
    """
    relevant = []
    for decision in decisions:
        bridge = decision.get("ReviewedSourceBridge")
        suppression = decision.get("SuppressedUpstreamClaim")
        if bridge and (bridge["Source"] == "nflverse.ff-player-ids"
                       or bridge.get("MissingESPNEvidence")):
            relevant.append((decision, bridge, False))
        elif suppression and suppression["Source"] == "nflverse.ff-player-ids":
            relevant.append((decision, suppression, True))
    if not relevant:
        return
    ff_rows = list(iter_csv(datasets["nflverse.ff-player-ids"].raw_path))
    player_rows = (list(iter_csv(datasets["nflverse.players"].raw_path))
                   if any(not suppression for _, _, suppression in relevant) else [])
    for decision, review, suppression in relevant:
        gsis = review["GSIS"]
        provenance = decision["Provenance"]
        if suppression:
            # Do not filter by GSIS first: a same-MFL row naming another
            # NFL person is counterevidence even if the correct row exists.
            rows = [r for r in ff_rows if clean(r.get("mfl_id")) == review["MFL"]]
        else:
            nfl_rows = [r for r in player_rows if clean(r.get("gsis_id")) == gsis]
            if len(nfl_rows) != 1:
                raise ValueError(f"{provenance}: reviewed crosswalk NFL GSIS anchor changed or ambiguous")
            if review["Source"] == "nflverse.ff-player-ids":
                espn, mfl = review["ESPN"], review["ExternalID"]
            else:
                if clean(nfl_rows[0].get("espn_id")):
                    continue  # the missing-only fallback is not in use
                espn, mfl = review["ExternalID"], review["MissingESPNEvidence"]["MFL"]
            rows = [r for r in ff_rows if clean(r.get("espn_id")) == espn
                    or clean(r.get("mfl_id")) == mfl]
        if any(clean(r.get("gsis_id")) not in (None, gsis) for r in rows):
            raise ValueError(f"{provenance}: reviewed crosswalk has contradictory raw GSIS")


def validate_reviewed_override_source_gsis_anchors(
    datasets: dict[str, Dataset], decisions: list[dict[str, Any]],
    existing_candidates: list[IdentityCandidate],
) -> None:
    """Check original NFL/FF override claims before any quarantine or suspension.

    Only applicable or being-isolated overrides are passed here. A vanished
    claim is not a contradictory claim. Other upstream candidate sources
    remain subject to the existing builder guard.
    """
    readers = {"nflverse.players": ids_from_players, "nflverse.ff-player-ids": ids_from_ff}
    raw_by_source: dict[str, list[dict[str, str]]] = {}
    for decision in decisions:
        claim = decision.get("OverriddenUpstreamClaim")
        if not claim or claim["Source"] not in readers:
            continue
        target_id = decision["TargetCanonicalPlayerID"]
        targets = [c for c in existing_candidates if c.existing_internal_id == target_id]
        if not targets:
            raise ValueError(f"{decision['Provenance']}: override target candidate missing")
        gsis = {c.ids["GSIS"] for c in targets if c.ids.get("GSIS")}
        source = claim["Source"]
        if source not in raw_by_source:
            raw_by_source[source] = [readers[source](r) for r in iter_csv(datasets[source].raw_path)]
        named = [ids for ids in raw_by_source[source]
                 if ids.get(claim["Provider"]) == claim["ExternalID"]]
        if len(gsis) > 1 or any(ids.get("GSIS") and ids["GSIS"] not in gsis for ids in named):
            raise ValueError(f"{decision['Provenance']}: overridden source claim has contradictory raw GSIS")


def _reviewed_birthdate_rows(
    player_rows: list[dict[str, str]],
    ff_rows: list[dict[str, str]],
    decisions: list[dict[str, Any]],
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, Any]]]:
    """Normalize copies of two exact corroborating source rows, never raw bytes."""
    diagnostics = []
    for decision in decisions:
        dob = decision.get("ReviewedBirthDateCorrection")
        if not dob:
            continue
        provenance = decision["Provenance"]
        nfl_index, ff_index = _reviewed_birthdate_source_rows(player_rows, ff_rows, decision)
        corrected, old = dob["CorrectedBirthDate"], dob["OldBirthDate"]
        for source, rows, index, field in (
            ("nflverse.players", player_rows, nfl_index, "birth_date"),
            ("nflverse.ff-player-ids", ff_rows, ff_index, "birthdate"),
        ):
            observed = clean(rows[index].get(field))
            if source != dob["Source"]:
                if observed != corrected:
                    raise ReviewedDecisionDrift(
                        decision, "reviewed-corroborating-dob-changed",
                        f"{provenance}: corroborating birthdate changed",
                    )
                continue
            if observed not in {old, corrected}:
                raise ReviewedDecisionDrift(
                    decision, "reviewed-raw-dob-changed",
                    f"{provenance}: reviewed birthdate changed: {observed}",
                )
            if observed == old:
                rows[index] = dict(rows[index], **{field: corrected})
                diagnostics.append({
                    "Source": source, "Reason": "reviewed_birthdate_correction",
                    "GSIS": dob["GSIS"], "ESPN": dob["ESPN"], "MFLID": dob["MFL"],
                    "Name": dob["Name"], "BirthDate": observed,
                    "ResolvedBirthDate": corrected,
                    "CanonicalPlayerID": decision["TargetCanonicalPlayerID"],
                    "Provenance": provenance,
                })
    return player_rows, ff_rows, diagnostics


def original_secondary_transfer_claim_absent(
    datasets: dict[str, Dataset],
    observation_season: int,
    ff_rows: list[dict[str, str]],
    token: tuple[str, str],
    anchors: set[tuple[str, str]],
) -> bool:
    """The existing missing-observation policy remains strictly absent-only."""
    return secondary_transfer_observation(datasets, observation_season, ff_rows, token, anchors) == "absent"


def secondary_transfer_observation(
    datasets: dict[str, Dataset],
    observation_season: int,
    ff_rows: list[dict[str, str]],
    token: tuple[str, str],
    anchors: set[tuple[str, str]],
    *,
    linked_sleeper_ids: frozenset[str] | None = None,
) -> str:
    """Classify original evidence before graph filtering.

    A single exact claim on an unlinked, strongly unanchored Sleeper row
    is disputed, not absent and not a proven second owner. All other
    counterclaims or malformed inputs remain ineligible for local hold.
    linked_sleeper_ids is the actual persisted/current candidate population.
    """
    provider, external = token
    if provider not in OPTIONAL_FF_TRANSFER_PROVIDERS:
        return "blocked"
    field = FF_ID_FIELDS[provider]
    if not ff_rows or any(field not in row or None in row or None in row.values()
                          for row in ff_rows):
        return "blocked"

    def counterclaim(row, *, sleeper_key=None):
        value = clean(row.get(field))
        if not value:
            return False
        if value == external:
            return True
        return any(
            clean(row.get(FF_ID_FIELDS[key])) == anchor
            or (key == "Sleeper" and
                anchor in {clean(sleeper_key), clean(row.get("player_id"))})
            for key, anchor in anchors if key in FF_ID_FIELDS
        )

    if any(counterclaim(row) for row in ff_rows):
        return "blocked"
    # The NFL identity input is required. Current roster/stat partitions
    # provide supplementary evidence if present; they do not supply these
    # secondary graph tokens. Do not treat historical partitions as current.
    players = datasets.get("nflverse.players")
    if players is None or not players.raw_path.is_file():
        return "blocked"
    for name in ("nflverse.players", "nflverse.rosters", "nflverse.weekly-rosters",
                 "nflverse.player-stats"):
        dataset = datasets.get(name)
        if dataset is None:
            continue
        path = dataset.raw_path
        if dataset.is_season_partitioned:
            path = path.parent / path.name.replace("{season}", str(observation_season))
        if not path.is_file():
            if name == "nflverse.players":
                return "blocked"
            continue
        for row in iter_csv(path):
            if field not in row:
                break  # CSV schema has no claim for this namespace.
            if None in row or None in row.values() or counterclaim(row):
                return "blocked"
    sleeper = datasets.get("sleeper.players")
    if sleeper is not None:
        if not sleeper.raw_path.is_file():
            return "blocked"
        raw = load_json(sleeper.raw_path)
        if not isinstance(raw, dict) or not raw:
            return "blocked"
        disputed = []
        for key, row in raw.items():
            if not isinstance(row, dict):
                return "blocked"
            if not counterclaim(row, sleeper_key=key):
                continue
            # This is not a same-person guess or an inactivity exception.
            # Only an exact token on an unlinked row with no strong anchor
            # can be held locally; an anchored/replacement claim is blocked.
            if (linked_sleeper_ids is None or str(key) in linked_sleeper_ids
                    or clean(row.get("player_id")) != str(key)
                    or clean(row.get(field)) != external
                    or any(clean(row.get(FF_ID_FIELDS[p])) for p in ANCHOR_ID_KEYS)):
                return "blocked"
            disputed.append(str(key))
        if disputed:
            return "disputed" if len(disputed) == 1 else "blocked"
    return "absent"


def raw_identity_candidates(
    repo_root: Path,
    datasets: dict[str, Dataset],
    reviewed_decisions: list[dict[str, Any]] | None = None,
    *, new_bridge_holds: tuple[dict[str, Any], ...] = (),
) -> tuple[list[IdentityCandidate], list[dict[str, str]], list[IdentityCandidate | None], list[dict[str, Any]]]:
    existing_replay_index = _existing_weak_replay_index(repo_root)
    candidates: list[IdentityCandidate] = []
    player_rows = list(iter_csv(datasets["nflverse.players"].raw_path))
    # Remove only the re-proven disputed field from the in-memory raw row,
    # before any anchor reconciliation. Raw cache files remain untouched.
    fields = {"PFR": "pfr_id", "ESPN": "espn_id", "PFF": "pff_id"}
    for hold in new_bridge_holds:
        provider, external, gsis = hold["Provider"], hold["ExternalID"], hold["GSIS"]
        matching = [i for i, row in enumerate(player_rows)
                    if ids_from_players(row).get(provider) == external]
        if (provider not in fields or len(matching) != 1
                or ids_from_players(player_rows[matching[0]]).get("GSIS") != gsis
                or sum(ids_from_players(row).get("GSIS") == gsis for row in player_rows) != 1):
            raise ValueError("new bridge hold source evidence changed before rebuild")
        index = matching[0]
        player_rows[index] = dict(player_rows[index])
        player_rows[index].pop(fields[provider])
    original_ff_rows = list(iter_csv(datasets["nflverse.ff-player-ids"].raw_path))
    player_rows, normalized_ff_rows, reviewed_diagnostics = _reviewed_birthdate_rows(
        player_rows, list(original_ff_rows), reviewed_decisions or [],
    )
    for row in player_rows:
        ids = ids_from_players(row)
        if not ids:
            continue
        name = clean(row.get("display_name"))
        birth_date = clean(row.get("birth_date"))
        position = clean(row.get("position"))
        candidates.append(
            IdentityCandidate(
                ids=ids,
                name=name,
                first_name=clean(row.get("first_name")) or clean(row.get("common_first_name")),
                last_name=clean(row.get("last_name")),
                birth_date=birth_date,
                position=position,
                latest_team=clean(row.get("latest_team")),
                source="nflverse.players",
                priority=10,
                existing_internal_id=_replay_existing_weak_identity(
                    existing_replay_index,
                    ids,
                    birth_date,
                    position,
                    name,
                ),
            )
        )

    anchors = _player_birthdate_anchors(player_rows)
    ff_rows: list[dict[str, str]] = []
    ff_candidates: list[IdentityCandidate | None] = []
    source_conflicts: list[dict[str, Any]] = list(reviewed_diagnostics)

    for original_row, row in zip(original_ff_rows, normalized_ff_rows, strict=True):
        ff_rows.append(original_row)
        raw_ids = ids_from_ff(row)
        ids = dict(raw_ids)
        name = clean(row.get("name"))
        birth_date = clean(row.get("birthdate"))
        candidate_birth_date = birth_date
        position = clean(row.get("position"))
        conflicting_anchors: list[dict[str, Any]] = []
        matching_anchors: list[dict[str, Any]] = []

        if birth_date:
            for key in ANCHOR_ID_KEYS:
                value = raw_ids.get(key)
                if not value:
                    continue
                expected_birth_dates = sorted(anchors.get((key, value), set()))
                if not expected_birth_dates:
                    continue
                detail = {
                    "Provider": key,
                    "ID": value,
                    "NFLVerseBirthDates": expected_birth_dates,
                }
                if birth_date in expected_birth_dates:
                    matching_anchors.append(detail)
                else:
                    conflicting_anchors.append(detail)

        if conflicting_anchors:
            corrected_birth_date = _corroborated_ff_birthdate_correction(
                raw_ids,
                birth_date,
                anchors,
            )
            if corrected_birth_date:
                candidate_birth_date = corrected_birth_date
                source_conflicts.append(
                    {
                        "Source": "nflverse.ff-player-ids",
                        "Reason": "birthdate_conflict_with_nflverse_players",
                        "QuarantineScope": "birthdate-only",
                        "Resolution": "strong_anchor_consensus",
                        "ResolvedBirthDate": corrected_birth_date,
                        "MFLID": raw_ids.get("MFL"),
                        "Name": name,
                        "BirthDate": birth_date,
                        "Position": position,
                        "DraftYear": clean(row.get("draft_year")),
                        "ConflictingAnchors": conflicting_anchors,
                        "MatchingAnchors": matching_anchors,
                        "SuppressedIDs": {},
                    }
                )
            else:
                conflicting_keys = {item["Provider"] for item in conflicting_anchors}
                if matching_anchors:
                    # One exact-birthdate anchor still identifies the person. Keep
                    # unrelated provider mappings and suppress only contradicted anchors.
                    suppressed = {
                        key: value
                        for key, value in raw_ids.items()
                        if key in conflicting_keys
                    }
                    ids = {
                        key: value
                        for key, value in raw_ids.items()
                        if key not in conflicting_keys
                    }
                    quarantine_scope = "mapping"
                else:
                    # No authoritative NFL anchor corroborates this row's birth date.
                    # Do not let provider-only IDs bootstrap a person from contradicted evidence.
                    suppressed = {key: value for key, value in raw_ids.items() if key != "MFL"}
                    ids = {"MFL": raw_ids["MFL"]} if raw_ids.get("MFL") else {}
                    quarantine_scope = "row"

                source_conflicts.append(
                    {
                        "Source": "nflverse.ff-player-ids",
                        "Reason": "birthdate_conflict_with_nflverse_players",
                        "QuarantineScope": quarantine_scope,
                        "MFLID": raw_ids.get("MFL"),
                        "Name": name,
                        "BirthDate": birth_date,
                        "Position": position,
                        "DraftYear": clean(row.get("draft_year")),
                        "ConflictingAnchors": conflicting_anchors,
                        "MatchingAnchors": matching_anchors,
                        "SuppressedIDs": suppressed,
                    }
                )

        candidate = None
        if ids:
            candidate = IdentityCandidate(
                ids=ids,
                name=name,
                first_name=None,
                last_name=None,
                birth_date=candidate_birth_date,
                position=position,
                latest_team=clean(row.get("team")),
                source="nflverse.ff-player-ids",
                priority=20,
                existing_internal_id=_replay_existing_weak_identity(
                    existing_replay_index,
                    ids,
                    candidate_birth_date,
                    position,
                    name,
                ),
            )
            candidates.append(candidate)
        ff_candidates.append(candidate)

    stats_dataset = datasets.get("nflverse.player-stats")
    if stats_dataset is not None:
        claimed_gsis = {
            candidate.ids["GSIS"]
            for candidate in candidates
            if candidate.ids.get("GSIS")
        }
        for gsis in sorted(_persisted_player_stats_gsis_ids(stats_dataset) - claimed_gsis):
            candidates.append(
                IdentityCandidate(
                    ids={"GSIS": gsis},
                    name=None,
                    first_name=None,
                    last_name=None,
                    birth_date=None,
                    position=None,
                    latest_team=None,
                    source="nflverse.player-stats",
                    priority=40,
                )
            )

    return candidates, ff_rows, ff_candidates, source_conflicts


# Fantasy positions of the app population (same set as Get-AppFantasyPosition).
_APP_FANTASY_POSITIONS = ("QB", "RB", "WR", "TE", "K")
# Provider spellings of the same NFL franchise that differ between Sleeper and
# nflverse. Interim table until the F3a team registry owns these aliases.
_TEAM_ALIASES = {"LAR": "LA", "WSH": "WAS"}


def normalize_nfl_team(team: str | None) -> str | None:
    value = clean(team)
    if value is None:
        return None
    value = value.upper()
    return _TEAM_ALIASES.get(value, value)


def _sleeper_fantasy_position(row: dict[str, Any]) -> str | None:
    primary = (clean(row.get("position")) or "").upper()
    if primary in _APP_FANTASY_POSITIONS:
        return primary
    for value in row.get("fantasy_positions") or []:
        candidate = (clean(value) or "").upper()
        if candidate in _APP_FANTASY_POSITIONS:
            return candidate
    return None


def _valid_iso_date(value: str | None) -> bool:
    if not value:
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _current_roster_rows(
    datasets: dict[str, Dataset],
    observation_season: int,
) -> list[dict[str, str]]:
    """Latest weekly row per GSIS from the persisted current-season nflverse roster.

    Returns an empty list when the dataset or the current-season partition is not
    available (for example before the season roster is published); the attribute
    bridge is then simply inactive and unmatched Sleeper players stay provisional.
    """
    dataset = datasets.get("nflverse.rosters")
    if dataset is None or not dataset.is_season_partitioned:
        return []
    path = dataset.raw_path.parent / dataset.raw_path.name.replace(
        "{season}", str(observation_season)
    )
    if not path.is_file():
        return []
    latest: dict[str, tuple[int, dict[str, str]]] = {}
    for row in iter_csv(path):
        gsis = clean(row.get("gsis_id"))
        if not gsis or not clean(row.get("team")):
            continue
        try:
            week = int(clean(row.get("week")) or 0)
        except ValueError:
            week = 0
        previous = latest.get(gsis)
        if previous is None or week >= previous[0]:
            latest[gsis] = (week, row)
    return [row for _, (_, row) in sorted(latest.items())]


def sleeper_player_candidates(
    repo_root: Path,
    datasets: dict[str, Dataset],
    observation_season: int,
    *,
    external_anchor_candidates: dict[tuple[str, str], list[IdentityCandidate]],
    persisted_sleeper_ids: set[str],
    other_sleeper_ids: set[str],
) -> tuple[list[IdentityCandidate], list[dict[str, Any]]]:
    """Identity candidates from the persisted Sleeper platform snapshot.

    Replaces the former ``app.Players`` evidence (#347 H1a). The snapshot is
    provider evidence, not an app output, so the identity builder no longer
    depends on ``public/data/Players.json``.

    Population: Sleeper records with an app fantasy position and a valid birth
    date that either carry a current NFL team or already have a persisted Sleeper
    mapping. Records outside that population neither create nor attach identities.

    Sleeper's birth date is descriptive only: it never vetoes or enables a merge
    except through the bridge below, because it can differ from nflverse.

    Evidence: the Sleeper ID, plus Sleeper's ``espn_id`` only for a new Sleeper ID
    and only when current external evidence corroborates it without contradicting
    the Sleeper ID (same rule as the former app bridge).
    Provider IDs such as Sleeper's ``gsis_id`` are deliberately not used.

    Rule ``sleeperCurrentRosterAttributeBridge``: a record whose Sleeper ID is new
    (no other source and no persisted identity holds it) may attach to exactly one
    current nflverse roster record when exact birth date, current team and
    position match, the match is unique on both sides and no provider ID
    contradicts it. Names play no role. Anything else stays provisional.
    """
    dataset = datasets.get("sleeper.players")
    if dataset is None or not dataset.raw_path.exists():
        return [], []
    raw = load_json(dataset.raw_path)
    if not isinstance(raw, dict):
        raise ValueError("Sleeper players source must be an object keyed by player_id")

    candidates: list[IdentityCandidate] = []
    for object_key, row in sorted(raw.items(), key=lambda item: str(item[0])):
        if not isinstance(row, dict):
            continue
        sleeper_id = clean(row.get("player_id")) or clean(object_key)
        if not sleeper_id:
            continue
        position = _sleeper_fantasy_position(row)
        birth_date = clean(row.get("birth_date"))
        if position is None or not _valid_iso_date(birth_date):
            continue
        team = normalize_nfl_team(row.get("team"))
        if team is None and sleeper_id not in persisted_sleeper_ids:
            continue
        ids = {"Sleeper": sleeper_id}
        espn = clean(row.get("espn_id"))
        known_sleeper_id = sleeper_id in persisted_sleeper_ids or sleeper_id in other_sleeper_ids
        # A Sleeper ID that other evidence already holds identifies the person on
        # its own; Sleeper's ESPN claim may contradict that holder and must not
        # create a second owner of the Sleeper ID. It only bridges new Sleeper IDs.
        if espn and not known_sleeper_id and external_anchor_candidates.get(("ESPN", espn)):
            external_values = {
                value
                for candidate in external_anchor_candidates[("ESPN", espn)]
                if (value := clean(candidate.ids.get("Sleeper")))
            }
            if not external_values - {sleeper_id}:
                ids["ESPN"] = espn
        candidates.append(
            IdentityCandidate(
                ids=ids,
                name=clean(row.get("full_name")),
                first_name=clean(row.get("first_name")),
                last_name=clean(row.get("last_name")),
                birth_date=None,
                descriptive_birth_date=birth_date,
                position=position,
                latest_team=team,
                source=SLEEPER_PLAYERS_SOURCE,
                priority=30,
            )
        )

    diagnostics: list[dict[str, Any]] = []
    roster_rows = _current_roster_rows(datasets, observation_season)
    roster_by_key: dict[tuple[str, str, str], list[str]] = defaultdict(list)
    for row in roster_rows:
        birth_date = clean(row.get("birth_date"))
        team = normalize_nfl_team(row.get("team"))
        position = (clean(row.get("position")) or "").upper()
        if birth_date and team and position:
            roster_by_key[(birth_date, team, position)].append(clean(row.get("gsis_id")) or "")

    sleeper_by_key: dict[tuple[str, str, str], list[IdentityCandidate]] = defaultdict(list)
    for candidate in candidates:
        if (
            candidate.ids["Sleeper"] in other_sleeper_ids
            or candidate.ids["Sleeper"] in persisted_sleeper_ids
            or "ESPN" in candidate.ids
            or not candidate.latest_team
        ):
            continue
        sleeper_by_key[
            (
                candidate.descriptive_birth_date or "",
                candidate.latest_team,
                candidate.position or "",
            )
        ].append(candidate)

    for key, bridged in sorted(sleeper_by_key.items()):
        gsis_values = roster_by_key.get(key, [])
        if len(gsis_values) == 1 and len(bridged) == 1:
            bridged[0].bridge_gsis = gsis_values[0]
        elif gsis_values:
            diagnostics.append(
                {
                    "Source": "identity-resolution",
                    "Reason": "sleeper_attribute_bridge_not_unique",
                    "BirthDate": key[0],
                    "Team": key[1],
                    "Position": key[2],
                    "SleeperIDs": sorted(item.ids["Sleeper"] for item in bridged),
                    "RosterGSISIDs": sorted(gsis_values),
                }
            )
    return candidates, diagnostics
