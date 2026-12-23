"""Full real-source replay gate for #1061. Never writes into the live checkout."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
from ci_tier import deep_only  # noqa: E402
from nfl_source_data_lib.common import load_registry  # noqa: E402
from nfl_source_data_lib.materialize import materialize  # noqa: E402
from provider_mapping_store import load_provider_mappings  # noqa: E402
from nfl_source_data_lib.identity_redirect import load_redirect_map  # noqa: E402
from nfl_source_data_lib.phase1 import _ODDS_FIELD_NAMES  # noqa: E402
from nfl_source_data_lib.player_profiles import _PROFILE_FIELDS  # noqa: E402
from nfl_source_data_lib.common import CANONICAL_SCHEMA_VERSION  # noqa: E402
from player_week_fantasy_materialize import (  # noqa: E402
    _week_finality, build_player_week_fantasy_dataset,
    output_path as pwf_output_path, write_dataset,
)
from team_week_performance_materialize import (  # noqa: E402
    discover_finalized_weeks, materialize_all_finalized,
)

SOURCE = TOOLS.parent
TARGETS = ((2024, 1), (2024, 2), (2025, 1))
POSITIONS = {"QB", "RB", "WR", "TE", "FB", "K"}


def snapshot(root: Path) -> dict[str, str]:
    """Hash all canonical NFL and source-audit outputs; raw evidence is input."""
    result = {}
    for directory in ("data-source/nfl", "data-source/audits", "data-canonical/nfl"):
        for path in sorted((root / directory).rglob("*.json")):
            digest = hashlib.sha256()
            with path.open("rb") as handle:
                for block in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(block)
            result[str(path.relative_to(root))] = digest.hexdigest()
    return result


def safe_frozen_enrichment(old: dict, new: dict) -> tuple[bool, int]:
    """Non-ID payloads, record ordering, and all existing IDs must be equal."""
    before = json.loads(json.dumps(old))
    after = json.loads(json.dumps(new))
    old_rows, new_rows = before.get("Records"), after.get("Records")
    if not isinstance(old_rows, list) or not isinstance(new_rows, list):
        return False, 0
    if len(old_rows) != len(new_rows):
        return False, 0
    filled = 0
    for old_row, new_row in zip(old_rows, new_rows, strict=True):
        old_id = old_row.pop("CanonicalPlayerID", None)
        new_id = new_row.pop("CanonicalPlayerID", None)
        if old_id not in (None, "") and old_id != new_id:
            return False, filled
        if old_id in (None, "") and new_id not in (None, ""):
            filled += 1
    return before == after, filled




def safe_current_roster_refresh(old: dict, new: dict) -> tuple[bool, int, int]:
    """Accept mutable live roster facts, never reassignment of an existing GSIS owner.

    Historical/finalized weekly rosters still use safe_frozen_enrichment and
    require exact non-identity parity. The current-season roster is not frozen:
    a newer persisted provider raw snapshot can legitimately change its facts.
    """
    if (old.get("Season") != new.get("Season") or
            old.get("Season") != 2026 or
            old.get("SourceDataset") != new.get("SourceDataset") or
            not old.get("SourceDataset")):
        return False, 0, 0

    def by_gsis(payload: dict) -> dict[str, str | None] | None:
        rows = payload.get("Records")
        if not isinstance(rows, list) or not rows:
            return None
        result: dict[str, str | None] = {}
        for row in rows:
            if not isinstance(row, dict):
                return None
            source_ids = row.get("SourceIDs") or {}
            if not isinstance(source_ids, dict):
                return None
            gsis = source_ids.get("GSIS")
            owner = row.get("CanonicalPlayerID")
            if owner and not gsis:
                return None  # Cannot audit an existing owner without its provider key.
            if gsis:
                key = str(gsis)
                if key in result and result[key] != owner:
                    return None  # A player on multiple teams must retain one owner.
                result[key] = owner
        return result if result else None

    before, after = by_gsis(old), by_gsis(new)
    if before is None or after is None:
        return False, 0, 0
    shared = before.keys() & after.keys()
    protected = [key for key in shared if before[key]]
    if not protected or any(before[key] != after[key] for key in protected):
        return False, 0, len(protected)
    filled = sum(1 for key in shared if not before[key] and after[key])
    return True, filled, len(protected)


def safe_current_weekly_observation_refresh(old: dict, new: dict) -> tuple[bool, int]:
    """Mutable (not finalized) current-season observation partitions may gain or revise rows
    between provider raw refresh and canonical publication, never change an existing owner.

    Used for independently refreshed weekly observation datasets (QBR, long gains). An
    existing (game, provider key, kind) row keeps its CanonicalPlayerID; finalized
    partitions are never accepted here. Returns (safe, protected_owner_count).
    """
    for field in ("Season", "SchemaVersion", "SourceDataset"):
        if old.get(field) != new.get(field) or old.get(field) in (None, ""):
            return False, 0
    if old.get("Finalized") is not False or new.get("Finalized") is not False:
        return False, 0

    def owners(payload: dict) -> dict[str, str | None] | None:
        rows = payload.get("Records")
        if not isinstance(rows, list):
            return None
        result: dict[str, str | None] = {}
        for row in rows:
            if not isinstance(row, dict) or not row.get("GameID"):
                return None
            source_ids = row.get("SourceIDs")
            if not isinstance(source_ids, dict) or not source_ids:
                return None
            key = json.dumps(
                [row["GameID"], row.get("GainType"), source_ids], sort_keys=True,
            )
            if key in result and result[key] != row.get("CanonicalPlayerID"):
                return None
            result[key] = row.get("CanonicalPlayerID")
        return result

    before, after = owners(old), owners(new)
    if before is None or after is None:
        return False, 0
    protected = [key for key in before.keys() & after.keys() if before[key]]
    if any(before[key] != after[key] for key in protected):
        return False, len(protected)
    return True, len(protected)


def safe_weekly_roster_replay(old: dict, new: dict) -> tuple[bool, int, bool]:
    """Frozen weekly facts must match; mutable current-season weeks keep GSIS owners."""
    if old.get("Finalized") is True or new.get("Finalized") is True:
        # Source partitions frozen after season close: only null -> player ID.
        safe, filled = safe_frozen_enrichment(old, new)
        return safe, filled, False
    if (old.get("Finalized") is not False or new.get("Finalized") is not False or
            old.get("Week") != new.get("Week") or
            not isinstance(old.get("Week"), int) or
            old.get("SourceDataset") != "nflverse.weekly-rosters" or
            new.get("SourceDataset") != "nflverse.weekly-rosters"):
        return False, 0, True
    safe, filled, _ = safe_current_roster_refresh(old, new)
    return safe, filled, True


def safe_current_profile_refresh(old: dict, new: dict) -> tuple[bool, int]:
    """Permit refreshed nflverse profile *facts*, never reassigned player identities.

    A profile is a derived projection of mutable provider raw facts, not a
    canonical identity owner. Its GSIS <-> CanonicalPlayerID pairs are stable for
    all continuing IDs; adding/removing provider rows is allowed.
    """
    expected_fields = {"CanonicalPlayerID", "GSISID"} | {
        output_field for output_field, _, _ in _PROFILE_FIELDS
    }

    def index(payload: dict) -> tuple[dict[str, str], dict[str, str]] | None:
        if (payload.get("SchemaVersion") != CANONICAL_SCHEMA_VERSION
                or payload.get("SourceDataset") != "nflverse.players"
                or set(payload) != {"SchemaVersion", "SourceDataset", "Records"}):
            return None
        records = payload.get("Records")
        if not isinstance(records, list) or not records:
            return None
        by_canonical: dict[str, str] = {}
        by_gsis: dict[str, str] = {}
        for row in records:
            if not isinstance(row, dict) or set(row) != expected_fields:
                return None
            cid, gsis = row["CanonicalPlayerID"], row["GSISID"]
            if not isinstance(cid, str) or not cid or not isinstance(gsis, str) or not gsis:
                return None
            if cid in by_canonical or gsis in by_gsis:
                return None
            by_canonical[cid] = gsis
            by_gsis[gsis] = cid
        return by_canonical, by_gsis

    previous, rebuilt = index(old), index(new)
    if previous is None or rebuilt is None:
        return False, 0
    old_canonical, old_gsis = previous
    new_canonical, new_gsis = rebuilt
    if any(old_canonical[cid] != new_canonical[cid] for cid in old_canonical.keys() & new_canonical.keys()):
        return False, 0
    if any(old_gsis[gsis] != new_gsis[gsis] for gsis in old_gsis.keys() & new_gsis.keys()):
        return False, 0
    return True, len(old_canonical.keys() & new_canonical.keys())


def safe_current_odds_refresh(old: dict, new: dict) -> bool:
    """A live odds refresh may update market quotes, never schedule identity."""
    before = json.loads(json.dumps(old))
    after = json.loads(json.dumps(new))
    if not isinstance(before.get("Games"), list) or not isinstance(after.get("Games"), list):
        return False
    for payload in (before, after):
        for game in payload["Games"]:
            for field in _ODDS_FIELD_NAMES.values():
                game.pop(field, None)
    return before == after


def safe_current_sleeper_refresh(old: dict, new: dict, reviewed_transfers=(), redirect=None) -> bool:
    """Reject ownership changes except exact confirmed season-scoped transfers.

    The caller must derive the allowed tuples from applicable adjudications,
    never from the observed output differences.
    """
    before, after = old.get("Records"), new.get("Records")
    if not isinstance(before, list) or not isinstance(after, list):
        return False
    new_by_id = {row.get("SleeperPlayerID"): row for row in after}
    if len(new_by_id) != len(after) or None in new_by_id:
        return False
    old_by_id = {row.get("SleeperPlayerID"): row for row in before}
    if len(old_by_id) != len(before) or None in old_by_id:
        return False
    allowed = set(reviewed_transfers)
    redirect = redirect or {}
    changes = {
        (str(player_id), record["CanonicalPlayerID"], new_by_id[player_id].get("CanonicalPlayerID"))
        for player_id, record in old_by_id.items()
        if record.get("CanonicalPlayerID") and player_id in new_by_id
        and record["CanonicalPlayerID"] != new_by_id[player_id].get("CanonicalPlayerID")
        # An automatic duplicate merge retires the old ID behind a permanent redirect.
        and redirect.get(record["CanonicalPlayerID"]) != new_by_id[player_id].get("CanonicalPlayerID")
    }
    rejected = changes - allowed
    print("#1756 Sleeper owner changes: " + json.dumps({
        "reviewed": sorted(changes & allowed), "unexpected": sorted(rejected, key=str)
    }), flush=True)
    return not rejected


def indexed_temporal_owner_lookup(payload):
    """Reuse the ordinary seasonal resolver without scanning every token repeatedly."""
    from collections import defaultdict
    from nfl_source_data_lib.common import normalize_legacy_canonical_player_fields
    from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
    by_token = defaultdict(lambda: {"Mappings": [], "Conflicts": []})
    normalized = normalize_legacy_canonical_player_fields(payload)
    for field in ("Mappings", "Conflicts"):
        for row in normalized.get(field, []):
            by_token[(row["Provider"], str(row["ExternalID"]))][field].append(row)
    def lookup(provider, token, year):
        return provider_mapping_lookup(by_token.get((provider, str(token)), {}), provider, token, year)
    return lookup


def current_snap_raw_fact_index(rows, season):
    """Independent field-by-field source evidence for newly published snap rows."""
    from nfl_source_data_lib.common import clean, as_int, as_float
    result = {}
    for raw in rows:
        token = clean(raw.get("pfr_player_id"))
        if not token:
            continue
        game, week = clean(raw.get("game_id")), as_int(raw.get("week"))
        if as_int(raw.get("season")) != season or not game or week is None:
            raise ValueError("Invalid current snap source season/game/week")
        key = (week, game, token)
        if key in result:
            raise ValueError(f"Duplicate current snap source key: {key}")
        result[key] = {
            "SourceIDs": {"PFR": token}, "GameID": game,
            "PFRGameID": clean(raw.get("pfr_game_id")),
            "GameType": clean(raw.get("game_type")), "Week": week,
            "PlayerName": clean(raw.get("player")), "Position": clean(raw.get("position")),
            "Team": clean(raw.get("team")), "OpponentTeam": clean(raw.get("opponent")),
            "OffenseSnaps": as_int(raw.get("offense_snaps")), "OffensePct": as_float(raw.get("offense_pct")),
            "DefenseSnaps": as_int(raw.get("defense_snaps")), "DefensePct": as_float(raw.get("defense_pct")),
            "SpecialTeamsSnaps": as_int(raw.get("st_snaps")), "SpecialTeamsPct": as_float(raw.get("st_pct")),
        }
    return result


def safe_current_pfr_product_refresh(old, new, *, season, product, reviewed_transfers,
                                     mapping_owner, draft_index=None, snap_raw_facts=None,
                                     snap_owner_pair=None):
    """Classify current snap/combine identity enrichments, never historical edits.

    Existing source facts must remain identical. An existing owner may change
    only for the exact confirmed token/from/to decision, and every changed
    resolution must agree with the unambiguous season-aware provider mapping.
    New current snap rows require exact independent raw evidence and matching
    graph/temporal ownership, including agreement on any unresolved null.
    """
    dataset = {"snap-counts": "nflverse.snap-counts", "combine": "nflverse.combine"}[product]
    if (old.get("Season") != season or new.get("Season") != season
            or old.get("SourceDataset") != dataset or new.get("SourceDataset") != dataset
            or {k: v for k, v in old.items() if k != "Records"} !=
               {k: v for k, v in new.items() if k != "Records"}):
        return False, []
    if product == "snap-counts" and old.get("Finalized") is not False:
        return False, []
    def index(payload):
        rows = payload.get("Records")
        if not isinstance(rows, list):
            return None
        result = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("SourceIDs"), dict):
                return None
            if product == "snap-counts":
                key = (row.get("GameID"), row["SourceIDs"].get("PFR"))
                if not all(key):
                    return None
            else:
                key = json.dumps([row["SourceIDs"], row.get("PlayerName"),
                                  row.get("Position"), row.get("School")], sort_keys=True)
            if key in result:
                return None
            result[key] = row
        return result
    before, after = index(old), index(new)
    if before is None or after is None or not before.keys() <= after.keys():
        return False, []
    # Current, non-finalized snap partitions can grow as games arrive.
    # Combine is not a live game feed and still requires identical row keys.
    added = after.keys() - before.keys()
    if added:
        if product != "snap-counts" or snap_raw_facts is None or snap_owner_pair is None:
            return False, []
        for game, token in added:
            row = after[(game, token)]
            facts = {k: v for k, v in row.items() if k != "CanonicalPlayerID"}
            if (row.get("Week") != new.get("Week")
                    or facts != snap_raw_facts.get((new.get("Week"), game, token))
                    or "CanonicalPlayerID" not in row):
                return False, []
            graph_owner, temporal_owner = snap_owner_pair(token)
            if graph_owner != temporal_owner or row["CanonicalPlayerID"] != graph_owner:
                return False, []
    changes = []
    ignored = {"CanonicalPlayerID"}
    if product == "combine":
        ignored |= {"IdentityResolution", "Draft"}
    for key in before:
        a, b = before[key], after[key]
        if a == b:
            continue
        if {k: v for k, v in a.items() if k not in ignored} != {k: v for k, v in b.items() if k not in ignored}:
            return False, changes
        old_id, new_id = a.get("CanonicalPlayerID"), b.get("CanonicalPlayerID")
        token = b["SourceIDs"].get("PFR")
        if not token or not new_id or mapping_owner("PFR", token, season) != new_id:
            return False, changes
        if old_id and old_id != new_id and (token, old_id, new_id) not in reviewed_transfers:
            return False, changes
        if product == "combine":
            if b.get("IdentityResolution") != {"Status": "resolved", "Provider": "PFR", "ExternalID": token}:
                return False, changes
            if draft_index is None or b.get("Draft") != draft_index.get((season, new_id)):
                return False, changes
        changes.append((token, old_id, new_id))
    return True, changes


def safe_current_fumble_append(old, new, *, season, gsis_owner):
    """Accept only source-keyed current-season additions; all old events stay exact."""
    if (old.get("Season") != season or new.get("Season") != season
            or old.get("Finalized") is not False or new.get("Finalized") is not False
            or old.get("SourceDataset") != "nflverse.special-teams-fumble-events"
            or {k: v for k, v in old.items() if k != "Records"} !=
               {k: v for k, v in new.items() if k != "Records"}):
        return False, 0
    def index(payload):
        rows = payload.get("Records")
        if not isinstance(rows, list):
            return None
        result = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("SourceIDs"), dict):
                return None
            key = (row.get("GameID"), row.get("PlayID"), row.get("EventType"), row["SourceIDs"].get("GSIS"))
            if any(v is None or v == "" for v in key) or key in result:
                return None
            result[key] = row
        return result
    before, after = index(old), index(new)
    if before is None or after is None or not before.keys() <= after.keys():
        return False, 0
    if any(row != after[key] for key, row in before.items()):
        return False, 0
    added = after.keys() - before.keys()
    if any(not after[key].get("CanonicalPlayerID") or
           gsis_owner(key[-1]) != after[key]["CanonicalPlayerID"] for key in added):
        return False, 0
    return True, len(added)


def _reviewed_mapping_replacements(decisions, season):
    """Only explicit reviewed current-year transfers or stale ESPN replacements."""
    replacements = {}
    for d in decisions:
        if not d.get("ReviewedSourceBridge") or d["Season"] != season:
            continue
        target = d["TargetCanonicalPlayerID"]
        for a in d["ProviderAssignments"]:
            provider, value = a["Provider"], a["ExternalID"]
            for source_id in d["SourceCanonicalPlayerIDs"]:
                replacements[(provider, value, source_id)] = (provider, value, target)
        if stale := d.get("StaleTargetESPN"):
            replacements[("ESPN", stale, target)] = (
                "ESPN", d["ReviewedSourceBridge"]["ExternalID"], target)
    return replacements


def _same_owner_espn_refresh_replacements(previous, rebuilt, oldmap, newmap, season):
    """Recognize the existing temporalModel policy, not a cross-person transfer.

    Only stale current-season ESPN claims from nflverse.players, present on the
    prior canonical row, may disappear. The same canonical GSIS owner must
    have a currently corroborated, unique, conflict-free ESPN replacement.
    All other interval years are still checked by _classify_mapping_losses.
    """
    from collections import defaultdict
    if season is None:
        return {}
    def tokens(row, provider):
        return {str(v) for v in [row.get("IDs", {}).get(provider),
                                 *((row.get("IDAliases") or {}).get(provider) or [])] if v}
    old_by_id = {r["CanonicalPlayerID"]: r for r in previous}
    new_by_id = {r["CanonicalPlayerID"]: r for r in rebuilt}
    new_espn = defaultdict(set)
    old_gsis = defaultdict(set)
    new_gsis = defaultdict(set)
    for r in previous:
        for v in tokens(r, "GSIS"):
            old_gsis[v].add(r["CanonicalPlayerID"])
    for r in rebuilt:
        for v in tokens(r, "GSIS"):
            new_gsis[v].add(r["CanonicalPlayerID"])
        for v in tokens(r, "ESPN"):
            new_espn[v].add(r["CanonicalPlayerID"])
    def active(row):
        return int(row["FirstObservedSeason"]) <= season <= int(row["LastObservedSeason"])
    current_mappings = defaultdict(set)
    current_sources = defaultdict(set)
    for row in newmap.get("Mappings", []):
        if row.get("Provider") != "ESPN" or not active(row):
            continue
        token = str(row["ExternalID"])
        owner = row["CanonicalPlayerID"]
        current_mappings[token].add(owner)
        current_sources[(token, owner)].update(row.get("Sources") or [])
    blocked = {
        str(row["ExternalID"])
        for payload in (oldmap, newmap) for row in payload.get("Conflicts", [])
        if row.get("Provider") == "ESPN" and active(row)
    }
    replacements = {}
    for row in oldmap.get("Mappings", []):
        if (row.get("Provider") != "ESPN" or not active(row)
                or set(row.get("Sources") or []) != {"nflverse.players"}):
            continue
        old, cid = str(row["ExternalID"]), row["CanonicalPlayerID"]
        if old in blocked or new_espn[old] or current_mappings[old]:
            continue
        before, after = old_by_id.get(cid), new_by_id.get(cid)
        if not before or not after or old not in tokens(before, "ESPN"):
            continue
        gsis = before.get("IDs", {}).get("GSIS")
        if (not gsis or after.get("IDs", {}).get("GSIS") != gsis
                or old_gsis[gsis] != {cid} or new_gsis[gsis] != {cid}):
            continue
        candidates = sorted(v for v in tokens(after, "ESPN")
                            if v not in blocked and new_espn[v] == {cid}
                            and current_mappings[v] == {cid}
                            and "nflverse.players" in current_sources[(v, cid)])
        if len(candidates) == 1:
            replacements[("ESPN", old, cid)] = ("ESPN", candidates[0], cid)
    return replacements


def _classify_mapping_losses(before, after, replacements, season):
    def covered(low, high, intervals):
        cursor = low
        for first, last in sorted(intervals):
            if first > cursor:
                break
            cursor = max(cursor, last + 1)
            if cursor > high:
                return True
        return cursor > high

    unexpected, reviewed = [], []
    for key, spans in before.items():
        for low, high in spans:
            if covered(low, high, after.get(key, [])):
                continue
            replacement = replacements.get(key)
            if (replacement and low <= season <= high
                    and covered(low, season - 1, after.get(key, []))
                    and covered(season + 1, high, after.get(key, []))
                    and covered(season, season, after.get(replacement, []))
                    and not covered(season, season, after.get(key, []))):
                reviewed.append((key, (low, high), replacement, season))
            else:
                unexpected.append((key, (low, high)))
    return unexpected, reviewed


def audit_provider_mapping_and_possible_duplicates(source, root, weekly_changed, previous, rebuilt,
                                                   decisions=(), season=None):
    """Read-only provider mapping and potential cross-provider duplicate risk audit."""
    from collections import defaultdict

    old_ids = {row["CanonicalPlayerID"] for row in previous}
    fresh = {row["CanonicalPlayerID"] for row in rebuilt if row["CanonicalPlayerID"] not in old_ids}

    def provider_index(rows):
        index = defaultdict(set)
        for row in rows:
            cid = row["CanonicalPlayerID"]
            for provider, token in (row.get("IDs") or {}).items():
                if token:
                    index[(provider, str(token))].add(cid)
            for provider, aliases in (row.get("IDAliases") or {}).items():
                for token in aliases or []:
                    if token:
                        index[(provider, str(token))].add(cid)
        return index

    old_tokens = provider_index(previous)
    oldmap = load_provider_mappings(source)
    newmap = load_provider_mappings(root)

    def claim_intervals(rows):
        claims = defaultdict(list)
        for row in rows:
            key = (str(row.get("Provider")), str(row.get("ExternalID")),
                   str(row.get("CanonicalPlayerID")))
            low = int(row.get("FirstObservedSeason") or 0)
            high = int(row.get("LastObservedSeason") or low)
            claims[key].append((low, high))
        return claims

    before = claim_intervals(oldmap.get("Mappings", []))
    after = claim_intervals(newmap.get("Mappings", []))

    reviewed_replacements = _reviewed_mapping_replacements(decisions, season)
    same_owner_replacements = _same_owner_espn_refresh_replacements(
        previous, rebuilt, oldmap, newmap, season,
    )
    replacements = {**same_owner_replacements, **reviewed_replacements}
    # Automatic duplicate merges retire the duplicate ID behind a permanent redirect; the claim lives on
    # under the redirect target (or stays under the duplicate), both are fine.
    redirect = load_redirect_map(root)
    def _redirected(claims):
        merged = {}
        for k, v in claims.items():
            merged.setdefault((k[0], k[1], redirect.get(k[2], k[2])), []).extend(v)
        return merged
    if redirect:
        before, after = _redirected(before), _redirected(after)
    lost_claims, reviewed_losses = _classify_mapping_losses(before, after, replacements, season)
    ordinary_refresh_losses = [row for row in reviewed_losses if row[0] not in reviewed_replacements]
    reviewed_losses = [row for row in reviewed_losses if row[0] in reviewed_replacements]
    active_owners = defaultdict(set)
    if season is not None:
        for (provider, token, cid), spans in after.items():
            if any(low <= season <= high for low, high in spans):
                active_owners[(provider, token)].add(cid)
    wrong_reviewed_owners = [
        (key, replacement, sorted(active_owners[replacement[:2]]))
        for key, replacement in replacements.items()
        if active_owners[replacement[:2]] != {replacement[2]}
        or key[2] in active_owners[key[:2]]
    ]
    old_by_token = defaultdict(list)
    for (provider, token, cid), intervals in before.items():
        for low, high in intervals:
            old_by_token[(provider, token)].append((cid, low, high))

    def conflict_signature(row):
        return (str(row.get("Provider")), str(row.get("ExternalID")),
                tuple(sorted(row.get("CanonicalPlayerIDs") or [])),
                int(row.get("FirstObservedSeason") or 0),
                int(row.get("LastObservedSeason") or 0))

    oldconf = {conflict_signature(row) for row in oldmap.get("Conflicts", [])}
    newconf = {conflict_signature(row) for row in newmap.get("Conflicts", [])}
    new_ambiguous = newconf - oldconf
    new_ambiguous_for_fresh = [entry for entry in new_ambiguous
                               if any(owner in fresh for owner in entry[2])]
    old_history = {json.dumps(row, sort_keys=True)
                   for row in oldmap.get("HistoricalResolutionConflicts", [])}
    new_history = {json.dumps(row, sort_keys=True)
                   for row in newmap.get("HistoricalResolutionConflicts", [])}
    old_name_dob = defaultdict(set)
    for row in previous:
        name = " ".join(str(row.get("Name") or "").casefold().split())
        dob = str(row.get("BirthDate") or "").strip()
        if name and dob:
            old_name_dob[(name, dob)].add(row["CanonicalPlayerID"])

    active_overlaps = {}
    season_overlaps = {}
    name_dob_matches = {}
    gsis_birthdays = defaultdict(set)
    seen_new = set()
    for relative_path in weekly_changed:
        year = int(relative_path.split("/")[3])
        records = json.loads((root / relative_path).read_text(encoding="utf-8"))["Records"]
        for row in records:
            cid = row.get("CanonicalPlayerID")
            if cid not in fresh:
                continue
            seen_new.add(cid)
            src = row.get("SourceIDs") or {}
            gsis = src.get("GSIS")
            dob = str(row.get("BirthDate") or "").strip()
            name = " ".join(str(row.get("PlayerName") or "").casefold().split())
            if gsis and dob:
                gsis_birthdays[gsis].add(dob)
            if name and dob and (matches := old_name_dob.get((name, dob))):
                name_dob_matches.setdefault(cid, [gsis, name, dob, sorted(matches)])
            for provider, token in src.items():
                if provider == "GSIS" or not token:
                    continue
                key = (provider, str(token))
                matches = old_tokens.get(key, set())
                if matches:
                    active_overlaps.setdefault((cid, provider, str(token)),
                                               [gsis, year, sorted(matches)])
                historical = sorted({owner for owner, low, high in old_by_token.get(key, [])
                                     if low <= year <= high})
                if historical:
                    season_overlaps.setdefault((cid, provider, str(token)),
                                               [gsis, year, historical])

    conflicting_birthdays = {gsis: sorted(dobs)
                             for gsis, dobs in gsis_birthdays.items() if len(dobs) > 1}
    report = {
        "old_mapping_count": len(oldmap.get("Mappings", [])),
        "new_mapping_count": len(newmap.get("Mappings", [])),
        "old_conflict_count": len(oldmap.get("Conflicts", [])),
        "new_conflict_count": len(newmap.get("Conflicts", [])),
        "lost_prior_mapping_intervals": len(lost_claims),
        "lost_prior_mapping_sample": lost_claims[:8],
        "reviewed_current_mapping_losses": len(reviewed_losses),
        "same_owner_espn_refresh_losses": len(ordinary_refresh_losses),
        "same_owner_espn_refresh_details": ordinary_refresh_losses,
        "reviewed_current_mapping_loss_details": reviewed_losses,
        "wrong_reviewed_mapping_owners": wrong_reviewed_owners,
        "new_ambiguous_conflict_keys": len(new_ambiguous),
        "removed_ambiguous_conflict_keys": len(oldconf - newconf),
        "new_conflicts_involving_new_identity": len(new_ambiguous_for_fresh),
        "new_identity_conflict_sample": new_ambiguous_for_fresh[:8],
        "prior_historical_resolution_conflicts": len(old_history),
        "rebuilt_historical_resolution_conflicts": len(new_history),
        "new_historical_resolution_conflicts": len(new_history - old_history),
        "lost_historical_resolution_conflicts": len(old_history - new_history),
        "new_identities_present_in_rewritten_rosters": len(seen_new),
        "new_identity_provider_overlap_count": len(active_overlaps),
        "new_identity_provider_overlap_sample": list(active_overlaps.items())[:12],
        "new_identity_season_valid_provider_overlap_count": len(season_overlaps),
        "new_identity_season_valid_provider_overlap_sample": list(season_overlaps.items())[:12],
        "name_and_dob_possible_duplicate_count": len(name_dob_matches),
        "name_and_dob_possible_duplicate_sample": list(name_dob_matches.items())[:12],
        "same_gsis_contradictory_birthdays_count": len(conflicting_birthdays),
        "same_gsis_contradictory_birthdays_sample": list(conflicting_birthdays.items())[:8],
    }
    print("#1061 provider and potential-duplicate audit: "
          + json.dumps(report, ensure_ascii=False), flush=True)
    return report


class CurrentReviewedProductRefreshTests(unittest.TestCase):
    def test_snap_owner_move_must_be_reviewed_and_temporally_unambiguous(self):
        def payload(owner, snaps=15):
            return {"Season": 2026, "Week": 1, "Finalized": False,
                    "SourceDataset": "nflverse.snap-counts", "SchemaVersion": 1,
                    "Records": [{"GameID": "game", "SourceIDs": {"PFR": "Test00"},
                                 "CanonicalPlayerID": owner, "DefenseSnaps": snaps}]}
        old, new = payload("NFLP-old"), payload("NFLP-new")
        allowed = {("Test00", "NFLP-old", "NFLP-new")}
        def check(a, b, transfers=allowed, owner="NFLP-new"):
            return safe_current_pfr_product_refresh(
                a, b, season=2026, product="snap-counts", reviewed_transfers=transfers,
                mapping_owner=lambda *_: owner)[0]
        self.assertTrue(check(old, new))
        self.assertFalse(check(old, new, set()))
        self.assertFalse(check(old, new, owner=None))
        self.assertFalse(check(old, payload("NFLP-new", 16)))
        self.assertFalse(check(dict(old, Finalized=True), dict(new, Finalized=True)))
        self.assertTrue(check(payload(None), new, set()))

    def test_current_snap_append_requires_exact_raw_facts_and_owner_agreement(self):
        raw = {"season": "2026", "week": "12", "game_id": "game", "pfr_player_id": "New00",
               "player": "New Player", "defense_snaps": "15", "defense_pct": "0.5"}
        evidence = current_snap_raw_fact_index([raw], 2026)
        row = dict(evidence[(12, "game", "New00")], CanonicalPlayerID="NFLP-new")
        old = {"Season": 2026, "Week": 12, "Finalized": False,
               "SourceDataset": "nflverse.snap-counts", "Records": []}
        new = dict(old, Records=[row])
        def check(a=old, b=new, facts=evidence, pair=("NFLP-new", "NFLP-new")):
            return safe_current_pfr_product_refresh(
                a, b, season=2026, product="snap-counts", reviewed_transfers=set(),
                mapping_owner=lambda *_: None, snap_raw_facts=facts,
                snap_owner_pair=lambda _: pair,
            )[0]
        self.assertTrue(check())
        self.assertFalse(check(facts={}))
        self.assertFalse(check(pair=("NFLP-new", None)))
        self.assertFalse(check(b=dict(new, Records=[dict(row, DefenseSnaps=16)])))
        self.assertFalse(check(b=dict(new, Records=[dict(row, CanonicalPlayerID="NFLP-wrong")])))
        self.assertFalse(check(b=dict(new, Records=[dict(row, Week=13)])))
        self.assertFalse(check(b=dict(new, Records=[row, row])))
        self.assertFalse(check(a=new, b=old))
        self.assertFalse(check(a=dict(old, Finalized=True), b=dict(new, Finalized=True)))
        self.assertTrue(check(b=dict(new, Records=[dict(row, CanonicalPlayerID=None)]), pair=(None, None)))
        self.assertFalse(check(b=dict(new, Records=[dict(row, CanonicalPlayerID=None)]), pair=(None, "NFLP-new")))
        with self.assertRaises(ValueError):
            current_snap_raw_fact_index([raw, raw], 2026)

    def test_indexed_temporal_lookup_matches_ordinary_conflict_aware_resolver(self):
        from nfl_source_data_lib.canonical_identity import provider_mapping_lookup
        def mapping(token, owner, first, last):
            return {"Provider": "PFR", "ExternalID": token, "CanonicalPlayerID": owner,
                    "FirstObservedSeason": first, "LastObservedSeason": last}
        payload = {"Mappings": [mapping("A", "NFLP-a", 2024, 2025),
                                mapping("A", "NFLP-b", 2026, 2026),
                                mapping("B", "NFLP-c", 2026, 2026)],
                   "Conflicts": [{"Provider": "PFR", "ExternalID": "B",
                                  "FirstObservedSeason": 2026, "LastObservedSeason": 2026,
                                  "CanonicalPlayerIDs": ["NFLP-c", "NFLP-d"]}]}
        lookup = indexed_temporal_owner_lookup(payload)
        for token in ("A", "B", "missing"):
            for year in (2024, 2025, 2026, 2027):
                self.assertEqual(provider_mapping_lookup(payload, "PFR", token, year),
                                 lookup("PFR", token, year))

    def test_combine_draft_link_is_checked_against_canonical_draft(self):
        def payload(owner, draft):
            return {"Season": 2026, "Finalized": True, "SourceDataset": "nflverse.combine",
                    "SchemaVersion": 1, "Records": [{"SourceIDs": {"PFR": "Test00"},
                    "PlayerName": "Test", "Position": "DT", "School": "Test",
                    "CanonicalPlayerID": owner,
                    "IdentityResolution": {"Status": "resolved", "Provider": "PFR", "ExternalID": "Test00"},
                    "Draft": draft}]}
        before = payload("NFLP-old", {"OverallPick": 1})
        after = payload("NFLP-new", None)
        opts = dict(season=2026, product="combine",
                    reviewed_transfers={("Test00", "NFLP-old", "NFLP-new")},
                    mapping_owner=lambda *_: "NFLP-new")
        self.assertTrue(safe_current_pfr_product_refresh(before, after, draft_index={}, **opts)[0])
        self.assertFalse(safe_current_pfr_product_refresh(
            before, after, draft_index={(2026, "NFLP-new"): {"OverallPick": 1}}, **opts)[0])

    def test_fumble_append_preserves_old_events_and_validates_new_owner(self):
        def row(play, owner):
            return {"GameID": "game", "PlayID": play, "EventType": "forced-fumble",
                    "SourceIDs": {"GSIS": str(play)}, "CanonicalPlayerID": owner}
        before = {"Season": 2026, "Week": 12, "Finalized": False,
                  "SourceDataset": "nflverse.special-teams-fumble-events", "Records": [row(1, "a")]}
        after = dict(before, Records=[row(1, "a"), row(2, "b")])
        self.assertEqual((True, 1), safe_current_fumble_append(before, after, season=2026, gsis_owner=lambda _: "b"))
        self.assertFalse(safe_current_fumble_append(before, after, season=2026, gsis_owner=lambda _: "c")[0])
        self.assertFalse(safe_current_fumble_append(before, dict(after, Records=[row(1, "c"), row(2, "b")]),
                                                   season=2026, gsis_owner=lambda _: "b")[0])


class SameOwnerESPNRefreshTests(unittest.TestCase):
    def test_exact_stale_anchor_refresh_only(self):
        old = {"CanonicalPlayerID": "NFLP-a", "IDs": {"GSIS": "00-0001234", "ESPN": "1"}}
        new = {"CanonicalPlayerID": "NFLP-a", "IDs": {"GSIS": "00-0001234", "ESPN": "2"}}
        def mapping(token, owner="NFLP-a", first=2026, last=2026, sources=None):
            return {"Provider": "ESPN", "ExternalID": token, "CanonicalPlayerID": owner,
                    "FirstObservedSeason": first, "LastObservedSeason": last,
                    "Sources": sources or ["nflverse.players"]}
        before = {"Mappings": [mapping("1")], "Conflicts": []}
        after = {"Mappings": [mapping("2")], "Conflicts": []}
        expected = {("ESPN", "1", "NFLP-a"): ("ESPN", "2", "NFLP-a")}
        check = _same_owner_espn_refresh_replacements
        self.assertEqual(expected, check([old], [new], before, after, 2026))
        self.assertEqual({}, check([old], [dict(new, IDs={"GSIS": "00-0009999", "ESPN": "2"})], before, after, 2026))
        self.assertEqual({}, check([old], [new], before,
                                   dict(after, Mappings=[mapping("2", "NFLP-b")]), 2026))
        self.assertEqual({}, check([old], [new], before,
                                   dict(after, Mappings=[mapping("2"), mapping("1", "NFLP-b")]), 2026))
        self.assertEqual({}, check([old], [new], before,
                                   dict(after, Conflicts=[mapping("2")]), 2026))
        self.assertEqual({}, check([old], [new], dict(before, Mappings=[mapping("1", sources=["nflverse.ff-player-ids"])]), after, 2026))
        self.assertEqual({}, check([old], [new], before,
                                   dict(after, Mappings=[mapping("2", sources=["nflverse.ff-player-ids"])]), 2026))
        self.assertEqual({}, check([old], [new], before,
                                   dict(after, Mappings=[mapping("2"), mapping("2", "NFLP-b")]), 2026))

    def test_alias_refresh_does_not_replace_other_active_alias_or_past_interval(self):
        old = {"CanonicalPlayerID": "NFLP-a", "IDs": {"GSIS": "00-0001234", "ESPN": "2"},
               "IDAliases": {"ESPN": ["1"]}}
        new = dict(old, IDAliases={"ESPN": ["3"]})
        def mapping(token, first, last, source):
            return {"Provider": "ESPN", "ExternalID": token, "CanonicalPlayerID": "NFLP-a",
                    "FirstObservedSeason": first, "LastObservedSeason": last, "Sources": [source]}
        before = {"Mappings": [mapping("1", 2024, 2025, "historical"), mapping("1", 2026, 2026, "nflverse.players")]}
        after = {"Mappings": [mapping("1", 2024, 2025, "historical"),
                              mapping("2", 2026, 2026, "nflverse.ff-player-ids"),
                              mapping("3", 2026, 2026, "nflverse.players")]}
        replacement = _same_owner_espn_refresh_replacements([old], [new], before, after, 2026)
        self.assertEqual({("ESPN", "1", "NFLP-a"): ("ESPN", "3", "NFLP-a")}, replacement)
        unexpected, accepted = _classify_mapping_losses(
            {("ESPN", "1", "NFLP-a"): [(2024, 2026)]},
            {("ESPN", "1", "NFLP-a"): [(2024, 2025)], ("ESPN", "3", "NFLP-a"): [(2026, 2026)]},
            replacement, 2026)
        self.assertFalse(unexpected)
        self.assertEqual(1, len(accepted))
        self.assertTrue(_classify_mapping_losses(
            {("ESPN", "1", "NFLP-a"): [(2024, 2026)]},
            {("ESPN", "3", "NFLP-a"): [(2026, 2026)]},
            replacement, 2026)[0])


class ReviewedMappingLossTests(unittest.TestCase):
    def test_only_exact_current_year_loss_with_replacement_is_allowed(self):
        old = ("Sleeper", "1", "NFLP-old")
        new = ("Sleeper", "1", "NFLP-new")
        before = {old: [(2024, 2026)]}
        after = {old: [(2024, 2025)], new: [(2026, 2026)]}
        unexpected, reviewed = _classify_mapping_losses(before, after, {old: new}, 2026)
        self.assertFalse(unexpected)
        self.assertEqual(1, len(reviewed))
        for bad in ({old: [(2024, 2024)], new: [(2026, 2026)]},
                    {old: [(2024, 2025)]},
                    {old: [(2024, 2025)], new: [(2025, 2025)]}):
            self.assertTrue(_classify_mapping_losses(before, bad, {old: new}, 2026)[0])
        self.assertTrue(_classify_mapping_losses(before, after, {}, 2026)[0])


class ReviewedSleeperRefreshTests(unittest.TestCase):
    def test_only_exact_confirmed_owner_transfer_is_accepted(self):
        old = {"Records": [{"SleeperPlayerID": "1", "CanonicalPlayerID": "NFLP-old"}]}
        new = {"Records": [{"SleeperPlayerID": "1", "CanonicalPlayerID": "NFLP-new"}]}
        self.assertFalse(safe_current_sleeper_refresh(old, new))
        self.assertTrue(safe_current_sleeper_refresh(old, new, {("1", "NFLP-old", "NFLP-new")}))
        self.assertFalse(safe_current_sleeper_refresh(old, new, {("1", "NFLP-third", "NFLP-new")}))
        self.assertFalse(safe_current_sleeper_refresh(old, new, {("2", "NFLP-old", "NFLP-new")}))


class MutableProfileRefreshTests(unittest.TestCase):
    @staticmethod
    def profile(records: list[dict]) -> dict:
        return {"SchemaVersion": CANONICAL_SCHEMA_VERSION,
                "SourceDataset": "nflverse.players", "Records": records}

    @staticmethod
    def row(cid: str, gsis: str, status: str = "ACT") -> dict:
        return {
            "CanonicalPlayerID": cid, "GSISID": gsis,
            **{field: None for field, _, _ in _PROFILE_FIELDS},
            "Status": status,
        }

    def test_mutable_facts_and_new_or_retired_profiles_do_not_change_owners(self):
        before = self.profile([self.row("NFLP-one", "00-001"),
                               self.row("NFLP-retired", "00-002")])
        after = self.profile([self.row("NFLP-one", "00-001", "INA"),
                              self.row("NFLP-new", "00-003")])
        self.assertEqual(safe_current_profile_refresh(before, after), (True, 1))

    def test_existing_canonical_or_gsis_identity_reassignment_is_rejected(self):
        old = self.profile([self.row("NFLP-one", "00-001")])
        for changed in (self.row("NFLP-one", "00-002"),
                        self.row("NFLP-two", "00-001")):
            with self.subTest(changed=changed):
                self.assertFalse(safe_current_profile_refresh(old, self.profile([changed]))[0])

    def test_duplicate_profile_keys_and_malformed_records_are_rejected(self):
        old = self.profile([self.row("NFLP-one", "00-001")])
        variants = [
            [self.row("NFLP-one", "00-001"), self.row("NFLP-one", "00-002")],
            [self.row("NFLP-one", "00-001"), self.row("NFLP-two", "00-001")],
            [{**self.row("NFLP-one", "00-001"), "Other": "unclassified"}],
            [{**self.row("NFLP-one", "00-001"), "GSISID": ""}],
        ]
        for rows in variants:
            with self.subTest(rows=rows):
                self.assertFalse(safe_current_profile_refresh(old, self.profile(rows))[0])

    def test_schema_and_source_contract_mismatch_fail_closed(self):
        old = self.profile([self.row("NFLP-one", "00-001")])
        for key, value in (("SourceDataset", "other"),
                           ("SchemaVersion", CANONICAL_SCHEMA_VERSION + 1),
                           ("Unclassified", "value")):
            with self.subTest(key=key):
                changed = {**old, key: value}
                self.assertFalse(safe_current_profile_refresh(old, changed)[0])


class MutableCurrentRosterRefreshTests(unittest.TestCase):
    @staticmethod
    def roster(records: list[dict]) -> dict:
        return {"Season": 2026, "SourceDataset": "nflverse.rosters", "Records": records}

    @staticmethod
    def player(gsis: str, owner: str | None, status: str = "ACT") -> dict:
        return {"SourceIDs": {"GSIS": gsis}, "CanonicalPlayerID": owner,
                "Status": status}

    def test_live_fact_and_population_changes_preserve_existing_owners(self):
        old = self.roster([self.player("00-001", "NFLP-one"),
                           self.player("00-002", None)])
        new = self.roster([self.player("00-001", "NFLP-one", "INA"),
                           self.player("00-002", "NFLP-two"),
                           self.player("00-003", "NFLP-three")])
        self.assertEqual(safe_current_roster_refresh(old, new), (True, 1, 1))
        self.assertFalse(safe_frozen_enrichment(old, new)[0])

    def test_previous_gsis_owner_cannot_be_reassigned_or_lost(self):
        old = self.roster([self.player("00-001", "NFLP-one")])
        for owner in ("NFLP-other", None):
            with self.subTest(owner=owner):
                new = self.roster([self.player("00-001", owner, "INA")])
                self.assertFalse(safe_current_roster_refresh(old, new)[0])

    def test_same_gsis_can_move_teams_without_losing_stable_identity(self):
        old = self.roster([self.player("00-001", "NFLP-one")])
        # The canonical season roster is keyed by (Team, GSIS), so a trade
        # can legitimately leave two rows for one player across teams.
        new = self.roster([self.player("00-001", "NFLP-one", "ACT"),
                           self.player("00-001", "NFLP-one", "INA")])
        self.assertEqual(safe_current_roster_refresh(old, new), (True, 0, 1))

    def test_conflicting_duplicate_or_unkeyed_resolved_player_fails_closed(self):
        old = self.roster([self.player("00-001", "NFLP-one")])
        conflicts = self.roster([self.player("00-001", "NFLP-one"),
                                 self.player("00-001", "NFLP-other")])
        unkeyed = self.roster([self.player("00-001", "NFLP-one"),
                               self.player("", "NFLP-two")])
        self.assertFalse(safe_current_roster_refresh(old, conflicts)[0])
        self.assertFalse(safe_current_roster_refresh(old, unkeyed)[0])

    def test_source_identity_and_season_contract_must_stay_equal(self):
        old = self.roster([self.player("00-001", "NFLP-one")])
        changed = self.roster([self.player("00-001", "NFLP-one", "INA")])
        for field, value in (("Season", 2025), ("SourceDataset", "different")):
            with self.subTest(field=field):
                bad = {**changed, field: value}
                self.assertFalse(safe_current_roster_refresh(old, bad)[0])

    def test_nonfinal_current_week_may_refresh_facts_not_gsis_owner(self):
        old = {**self.roster([self.player("00-001", "NFLP-one")]),
               "Week": 1, "Finalized": False,
               "SourceDataset": "nflverse.weekly-rosters"}
        new = {**old, "Records": [self.player("00-001", "NFLP-one", "INA")]}
        self.assertEqual(safe_weekly_roster_replay(old, new), (True, 0, True))
        switched = {**new, "Records": [self.player("00-001", "NFLP-other", "INA")]}
        self.assertFalse(safe_weekly_roster_replay(old, switched)[0])
        different_week = {**new, "Week": 2}
        self.assertFalse(safe_weekly_roster_replay(old, different_week)[0])

    def test_finalized_week_requires_full_nonidentity_parity(self):
        old = {**self.roster([self.player("00-001", "NFLP-one")]),
               "Season": 2025, "Week": 1, "Finalized": True,
               "SourceDataset": "nflverse.weekly-rosters"}
        changed_facts = {**old, "Records": [self.player("00-001", "NFLP-one", "INA")]}
        self.assertFalse(safe_weekly_roster_replay(old, changed_facts)[0])
        enriched = {**old, "Records": [self.player("00-001", "NFLP-one")]}
        self.assertEqual(safe_weekly_roster_replay(old, enriched), (True, 0, False))


class LiveWeeklyObservationRefreshTests(unittest.TestCase):
    @staticmethod
    def payload(rows, finalized=False):
        return {"Season": 2099, "SchemaVersion": 2, "SourceDataset": "x.obs",
                "Finalized": finalized, "Records": rows}

    @staticmethod
    def row(game, gsis, owner, kind=None):
        return {"GameID": game, "GainType": kind, "SourceIDs": {"GSIS": gsis},
                "CanonicalPlayerID": owner}

    def test_new_and_revised_rows_keep_existing_owners(self):
        old = self.payload([self.row("g1", "a", "P1")])
        new = self.payload([self.row("g1", "a", "P1"), self.row("g2", "b", "P2")])
        self.assertEqual(safe_current_weekly_observation_refresh(old, new), (True, 1))

    def test_owner_reassignment_finalized_and_contract_drift_are_rejected(self):
        old = self.payload([self.row("g1", "a", "P1")])
        self.assertFalse(safe_current_weekly_observation_refresh(
            old, self.payload([self.row("g1", "a", "P9")]))[0])
        self.assertFalse(safe_current_weekly_observation_refresh(
            self.payload([self.row("g1", "a", "P1")], True), old)[0])
        other = {**old, "SourceDataset": "y"}
        self.assertFalse(safe_current_weekly_observation_refresh(old, other)[0])
        unkeyed = self.payload([{"GameID": "g1", "CanonicalPlayerID": "P1"}])
        self.assertFalse(safe_current_weekly_observation_refresh(old, unkeyed)[0])


@deep_only("full real-source scratch replay (15-20 min)")
class HistoricalIdentityIsolatedFullReplay(unittest.TestCase):
    @unittest.skipUnless(
        (SOURCE / "data-source/nfl/identities/players.json").is_file(),
        "Requires persisted canonical NFL sources",
    )
    def test_real_source_materialization_and_second_no_op(self):
        with tempfile.TemporaryDirectory(prefix="nfl-1061-source-replay-") as scratch:
            root = Path(scratch)
            # Real copies, NEVER hardlinks or symlinks for writable canonical data.
            shutil.copytree(SOURCE / "data-source", root / "data-source")
            # M3a (#1618): the Combine 2024 pilot partition lives under data-canonical.
            if (SOURCE / "data-canonical").is_dir():
                shutil.copytree(SOURCE / "data-canonical", root / "data-canonical")
            app = root / "public/data"
            app.mkdir(parents=True)
            players = SOURCE / "public/data/Players.json"
            if players.is_file():
                shutil.copy2(players, app / "Players.json")
            past = SOURCE / "public/data/past_seasons"
            if past.is_dir():
                (app / "past_seasons").mkdir()
                for file in sorted(past.glob("Players_*.json")):
                    shutil.copy2(file, app / "past_seasons" / file.name)

            # Downstream producers also need canonical manual league metadata and
            # the unchanged FantasyRelevance PowerShell slot-eligibility bridge.
            # These are disposable test copies, never production write targets.
            shutil.copytree(SOURCE / "data-meta", root / "data-meta")
            shutil.copytree(SOURCE / "public/requests/utils", root / "public/requests/utils")

            baseline = snapshot(root)
            old_rosters = {
                (year, week): json.loads((root /
                    f"data-source/nfl/weekly-rosters/{year}/{week:02d}.json").read_text(encoding="utf-8"))
                for year, week in TARGETS
            }
            datasets = {d.id: d for d in load_registry(root) if d.materialize}
            from nfl_source_data_lib.identity import current_identity_adjudication_state
            from nfl_source_data_lib.materialize import _observation_season
            season = _observation_season(root)
            decisions, _ = current_identity_adjudication_state(root, season)
            reviewed_sleeper_transfers = {
                (a["ExternalID"], source, d["TargetCanonicalPlayerID"])
                for d in decisions if d.get("ReviewedSourceBridge")
                for a in d["ProviderAssignments"] if a["Provider"] == "Sleeper"
                for source in d["SourceCanonicalPlayerIDs"]
            }
            first = materialize(root, datasets, force=False)
            once = snapshot(root)
            paths = sorted(set(baseline) | set(once))
            changed = [p for p in paths if baseline.get(p) != once.get(p)]
            fixed = {
                "data-source/nfl/identities/players.json",
                "data-source/nfl/identities/provider-mappings.json",
                "data-source/audits/nfl-source-data-audit.json",
            }
            prefixes = ("data-source/nfl/weekly-rosters/", "data-source/nfl/player-stats/",
                        "data-source/nfl/identities/provider-mappings/")
            # Current-season roster facts are mutable between provider raw
            # fetch and canonical publication. Preserve the strict identity-only
            # check when facts are equal; otherwise require unchanged ownership
            # for every continuing GSIS rather than rejecting legitimate facts.
            # Frozen historical weekly rosters below retain full field parity.
            current_roster = "data-source/nfl/rosters/2026.json"
            if current_roster in changed:
                old_current = json.loads((SOURCE / current_roster).read_text(encoding="utf-8"))
                new_current = json.loads((root / current_roster).read_text(encoding="utf-8"))
                identity_only, current_filled = safe_frozen_enrichment(old_current, new_current)
                if identity_only:
                    self.assertGreater(current_filled, 0, "Current roster changed without identity enrichment")
                    preserved = None
                else:
                    current_safe, current_filled, preserved = safe_current_roster_refresh(
                        old_current, new_current,
                    )
                    self.assertTrue(
                        current_safe,
                        "Current roster 2026 changed an existing GSIS identity or its source contract",
                    )
                print(
                    f"#1061 current roster 2026: identity_only={identity_only}, "
                    f"newly_filled={current_filled}, preserved_owners={preserved}",
                    flush=True,
                )
                fixed.add(current_roster)

            weekly_changed = [p for p in changed if p.startswith("data-source/nfl/weekly-rosters/")]
            weekly_filled = 0
            live_weekly_refreshes = 0
            for relative_path in weekly_changed:
                old_week = json.loads((SOURCE / relative_path).read_text(encoding="utf-8"))
                new_week = json.loads((root / relative_path).read_text(encoding="utf-8"))
                safe, filled, is_live = safe_weekly_roster_replay(old_week, new_week)
                self.assertTrue(safe, f"Unexpected factual/identity drift in {relative_path}")
                weekly_filled += filled
                live_weekly_refreshes += int(is_live)
            print(
                f"#1061 all changed weekly rosters: "
                f"partitions={len(weekly_changed)}, "
                f"mutable_current_partitions={live_weekly_refreshes}, "
                f"newly_filled={weekly_filled}, frozen_non_identity_drift=0",
                flush=True,
            )
            # This test compares a live repository snapshot with a full rebuild.
            # Concurrent NFL Source raw updates can leave *other* canonical
            # read models temporarily stale while the identity fix remains
            # isolated. Classify only the two known independently owned live
            # producer outputs, and validate their unaffected invariant fields:
            # never ignore arbitrary new changed paths or identity reassignment.
            live_odds = "data-source/nfl/schedule-odds/2026.json"
            if live_odds in changed:
                old_odds = json.loads((SOURCE / live_odds).read_text(encoding="utf-8"))
                new_odds = json.loads((root / live_odds).read_text(encoding="utf-8"))
                self.assertTrue(
                    safe_current_odds_refresh(old_odds, new_odds),
                    "Odds refresh changed schedule facts, not just market quotes",
                )
                fixed.add(live_odds)
            for live_observation in (
                "data-source/nfl/qbr-week/2026.json",
                "data-source/nfl/player-game-long-gains/2026.json",
            ):
                if live_observation in changed:
                    old_obs = json.loads((SOURCE / live_observation).read_text(encoding="utf-8"))
                    new_obs = json.loads((root / live_observation).read_text(encoding="utf-8"))
                    obs_safe, obs_owners = safe_current_weekly_observation_refresh(old_obs, new_obs)
                    self.assertTrue(
                        obs_safe,
                        f"Live weekly observation refresh changed an existing owner: {live_observation}",
                    )
                    print(f"#1061 live weekly observation {live_observation}: preserved_owners={obs_owners}",
                          flush=True)
                    fixed.add(live_observation)
            live_sleeper = "data-source/nfl/platform/sleeper/players.json"
            if live_sleeper in changed:
                old_sleeper = json.loads((SOURCE / live_sleeper).read_text(encoding="utf-8"))
                new_sleeper = json.loads((root / live_sleeper).read_text(encoding="utf-8"))
                self.assertTrue(
                    safe_current_sleeper_refresh(old_sleeper, new_sleeper, reviewed_sleeper_transfers,
                                                 load_redirect_map(root)),
                    "Sleeper raw refresh re-mapped a previously owned provider ID",
                )
                fixed.add(live_sleeper)
            print(
                "#1061 independent live raw refresh outputs: "
                f"odds={live_odds in changed}, sleeper={live_sleeper in changed}, "
                "schedule_identity_and_sleeper_owner_safe=True",
                flush=True,
            )
            # nflverse.players raw is refreshed independently of the last
            # canonical profile projection. Mutable profile attributes (e.g.
            # Status/LatestTeam) are not identity drift; all continuing source
            # GSIS-to-canonical assignments must remain unchanged.
            live_profiles = "data-source/nfl/player-profiles/nflverse.json"
            if live_profiles in changed:
                old_profiles = json.loads((SOURCE / live_profiles).read_text(encoding="utf-8"))
                new_profiles = json.loads((root / live_profiles).read_text(encoding="utf-8"))
                safe_profiles, preserved_profiles = safe_current_profile_refresh(
                    old_profiles, new_profiles,
                )
                self.assertTrue(safe_profiles, "Live NFL profile refresh changed an existing GSIS identity or schema")
                print(
                    f"#1061 independent live nflverse player profiles: "
                    f"stable_existing_owners={preserved_profiles}",
                    flush=True,
                )
                fixed.add(live_profiles)
            # Only the reviewed current-season PFR corrections and verified
            # null fills may affect snap/combine identity output. Frozen source
            # facts and all unrelated output paths retain their existing gate.
            from nfl_source_data_lib.canonical_identity import identity_lookup
            from nfl_source_data_lib.common import iter_csv
            from nfl_source_data_lib.combine import _draft_index
            new_identity = json.loads((root / "data-source/nfl/identities/players.json").read_text(
                encoding="utf-8"))["Players"]
            new_mapping = load_provider_mappings(root)
            current_lookup = identity_lookup(new_identity)
            temporal_owner = indexed_temporal_owner_lookup(new_mapping)
            snap_raw_facts = current_snap_raw_fact_index(
                iter_csv(datasets["nflverse.snap-counts"].raw_path_for(season)), season,
            )
            reviewed_pfr_transfers = {
                (a["ExternalID"], source, d["TargetCanonicalPlayerID"])
                for d in decisions if d.get("ReviewedSourceBridge")
                for a in d["ProviderAssignments"] if a["Provider"] == "PFR"
                for source in d["SourceCanonicalPlayerIDs"]
            }
            def mapping_owner(provider, token, year):
                owner = temporal_owner(provider, token, year)
                if owner != current_lookup.get((provider, token)):
                    return None
                return owner
            draft_path = root / f"data-canonical/nfl/draft/{season}.json"
            draft_index = _draft_index({season: json.loads(draft_path.read_text(encoding="utf-8"))})
            for path in changed:
                if path in (f"data-source/nfl/combine/{season}.json",
                            f"data-canonical/nfl/combine/{season}.json") or path.startswith(
                        f"data-source/nfl/snap-counts/{season}/") or path.startswith(
                        f"data-canonical/nfl/snap-counts/{season}/"):
                    if not (SOURCE / path).exists() or not (root / path).exists():
                        continue
                    a = json.loads((SOURCE / path).read_text(encoding="utf-8"))
                    b = json.loads((root / path).read_text(encoding="utf-8"))
                    product = "combine" if "/combine/" in path else "snap-counts"
                    safe, changes = safe_current_pfr_product_refresh(
                        a, b, season=season, product=product,
                        reviewed_transfers=reviewed_pfr_transfers,
                        mapping_owner=mapping_owner, draft_index=draft_index,
                        snap_raw_facts=snap_raw_facts,
                        snap_owner_pair=lambda token: (current_lookup.get(("PFR", token)),
                                                       temporal_owner("PFR", token, season)),
                    )
                    print(f"#1756 current {product} identity diff: {path} safe={safe} changes={changes}", flush=True)
                    if safe:
                        fixed.add(path)
                elif path.startswith(f"data-source/nfl/special-teams-fumble-events/{season}/"):
                    if not (SOURCE / path).exists() or not (root / path).exists():
                        continue
                    a = json.loads((SOURCE / path).read_text(encoding="utf-8"))
                    b = json.loads((root / path).read_text(encoding="utf-8"))
                    safe, added = safe_current_fumble_append(
                        a, b, season=season, gsis_owner=lambda token: current_lookup.get(("GSIS", token)),
                    )
                    print(f"#1756 current fumble append: {path} safe={safe} added={added}", flush=True)
                    if safe:
                        fixed.add(path)
            unexpected = [p for p in changed if p not in fixed and not p.startswith(prefixes)]
            print(
                "#1061 real isolated materialization: "
                f"canonical_players={first['identityCount']}, "
                f"changed_outputs={len(changed)}, unexpected={len(unexpected)}, "
                f"changed_paths={changed[:90]}, unexpected_paths={unexpected[:30]}",
                flush=True,
            )

            prior_ids = {
                row["CanonicalPlayerID"]
                for row in json.loads((SOURCE / "data-source/nfl/identities/players.json")
                                      .read_text(encoding="utf-8"))["Players"]
            }
            replay_ids = {
                row["CanonicalPlayerID"]
                for row in json.loads((root / "data-source/nfl/identities/players.json")
                                      .read_text(encoding="utf-8"))["Players"]
            }
            self.assertFalse(prior_ids - replay_ids, "Previously issued identities disappeared")
            print(f"#1061 newly added canonical identities={len(replay_ids - prior_ids)}", flush=True)
            old_players = json.loads((SOURCE / "data-source/nfl/identities/players.json")
                                     .read_text(encoding="utf-8"))["Players"]
            new_players = json.loads((root / "data-source/nfl/identities/players.json")
                                     .read_text(encoding="utf-8"))["Players"]
            impact = audit_provider_mapping_and_possible_duplicates(
                SOURCE, root, weekly_changed, old_players, new_players, decisions, season,
            )
            self.assertFalse(impact["lost_prior_mapping_intervals"],
                             "Existing provider mapping validity was lost in source replay")
            # Persisted V2 (#1768) deliberately holds an owner-approved reviewed
            # secondary token instead of transferring it: the held token must have
            # NO active owner. Only that exact hold is exempt; every other reviewed
            # transfer must still be reflected in the mappings.
            held_secondary = {
                (str(h["Provider"]), str(h["ExternalID"]), str(h["CanonicalPlayerID"]))
                for h in first.get("reviewedSecondaryHolds") or []
            }
            wrong_reviewed = [
                row for row in impact["wrong_reviewed_mapping_owners"]
                if not (tuple(str(v) for v in row[1]) in held_secondary and not row[2])
            ]
            self.assertFalse(wrong_reviewed,
                             f"Reviewed current transfers not reflected in mappings: {wrong_reviewed[:10]}")
            self.assertFalse(impact["new_conflicts_involving_new_identity"],
                             "New canonical identity appears in ambiguous provider claim")
            self.assertFalse(impact["new_identity_season_valid_provider_overlap_count"],
                             "New roster-only GSIS identity overlaps an existing provider owner in the same season; adjudication required")
            self.assertFalse(impact["lost_historical_resolution_conflicts"],
                             "Existing historical mapping conflict provenance was lost")

            for year, week in TARGETS:
                path = root / f"data-source/nfl/weekly-rosters/{year}/{week:02d}.json"
                result = json.loads(path.read_text(encoding="utf-8"))
                safe, filled = safe_frozen_enrichment(old_rosters[(year, week)], result)
                unresolved = [
                    row for row in result["Records"]
                    if row.get("Position") in POSITIONS
                    and row.get("Status") != "RET"
                    and not row.get("CanonicalPlayerID")
                ]
                print(
                    f"#1061 {year}/W{week:02d}: "
                    f"frozen_non_id_equal={safe}, newly_filled={filled}, "
                    f"relevant_unresolved={len(unresolved)}",
                    flush=True,
                )
                self.assertTrue(safe, f"Frozen facts or existing identities changed: {path}")
                self.assertFalse(unresolved, f"Unresolved PWF-relevant rows: {path}")
                old_relevant_unresolved = [
                    row for row in old_rosters[(year, week)]["Records"]
                    if row.get("Position") in POSITIONS
                    and row.get("Status") != "RET"
                    and not row.get("CanonicalPlayerID")
                ]
                if old_relevant_unresolved:
                    self.assertGreater(filled, 0, f"No identity enrichment: {path}")

            second = materialize(root, datasets, force=False)
            twice = snapshot(root)
            drift = sorted(p for p in set(once) | set(twice) if once.get(p) != twice.get(p))
            print(
                f"#1061 second isolated materialization: changed={len(drift)}, "
                f"identityChanged={second['identityChanged']}, "
                f"mappingsChanged={second['providerMappingsChanged']}, "
                f"drift_paths={drift[:30]}",
                flush=True,
            )
            self.assertFalse(drift, f"Second run not a no-op: {drift[:30]}")
            self.assertFalse(unexpected, f"Unexpected canonical outputs: {unexpected[:30]}")

    @unittest.skipUnless(
        (SOURCE / "data-source/nfl/identities/players.json").is_file(),
        "Requires persisted canonical NFL sources",
    )
    def test_downstream_pwf_twp_on_persisted_source(self):
        """PWF/TWP acceptance directly on the checked-in canonical source.

        Split from the materialization replay so both run as parallel Deep
        shards. The materialization replay (previous test) proves the persisted
        source is a fixed point; here a fail-closed guard re-checks the
        identity precondition PWF depends on instead of assuming it. The
        source is only read (symlink); every write goes to the scratch root's
        data-derived tree. Nothing leaves the scratch root.
        """
        with tempfile.TemporaryDirectory(prefix="nfl-1061-downstream-") as scratch:
            root = Path(scratch)
            # Real data-source and data-source/nfl directories with symlinked children: the
            # strict family owner rejects a symlink anywhere on the (absent) legacy route.
            for rel in ("data-source", "data-source/nfl"):
                (root / rel).mkdir(parents=True, exist_ok=True)
                for child in sorted((SOURCE / rel).iterdir()):
                    if rel == "data-source" and child.name == "nfl":
                        continue
                    (root / rel / child.name).symlink_to(child, target_is_directory=child.is_dir())
            # Real copy: the owner rejects a symlink anywhere on the active canonical route too.
            shutil.copytree(SOURCE / "data-canonical", root / "data-canonical")
            shutil.copytree(SOURCE / "data-meta", root / "data-meta")
            shutil.copytree(SOURCE / "public/requests/utils", root / "public/requests/utils")
            # Guard: PWF-relevant rows of the target weeks must be identity
            # resolved in the persisted source, as the replay shard requires.
            for year, week in TARGETS:
                path = SOURCE / f"data-source/nfl/weekly-rosters/{year}/{week:02d}.json"
                records = json.loads(path.read_text(encoding="utf-8"))["Records"]
                unresolved = [
                    r for r in records
                    if r.get("Position") in POSITIONS and r.get("Status") != "RET"
                    and not r.get("CanonicalPlayerID")
                ]
                self.assertFalse(unresolved, f"Persisted source not materialized: {path}")

            # Cross-PR acceptance: #1060's historical producer is not merged,
            # so exercise its existing PWF calculation/finality primitives on
            # this safely corrected Source copy, then the real strict TWP
            # materializer. No derived data or app output leaves the scratch root.
            targets = discover_finalized_weeks(root, league_id="nfl-reise")
            self.assertGreaterEqual(len(targets), 39, "Expected at least 39 finalized league weeks")
            pwf_blocked = []
            pwf_ready = 0
            pwf_compared = 0
            for league_id, year, week in targets:
                try:
                    complete, game_ids = _week_finality(root, season=year, week=week)
                    if complete is not True or not game_ids:
                        raise ValueError("NFL week finality not proven")
                    payload = build_player_week_fantasy_dataset(
                        root, league_id=league_id, season=year, week=week,
                    )
                    metadata = payload.get("Materialization") or {}
                    if (
                        metadata.get("ActualScoringEvidenceFinalized") is not True
                        or metadata.get("TargetRosterProvisional") is not False
                        or not isinstance(payload.get("Records"), list)
                        or not payload["Records"]
                    ):
                        raise ValueError("PWF final actual or target roster evidence incomplete")
                    target = pwf_output_path(
                        root, league_id=league_id, season=year, week=week,
                    )
                    write_dataset(target, payload)
                    pwf_compared += len(payload["Records"])
                    pwf_ready += 1
                except (ValueError, TypeError, KeyError, OSError) as error:
                    pwf_blocked.append((year, week, str(error)))
            print(
                f"#1061 downstream historical PWF strict preflight: "
                f"targets={len(targets)}, ready={pwf_ready}, "
                f"blocked={len(pwf_blocked)}, records={pwf_compared}, "
                f"blockers={pwf_blocked[:10]}",
                flush=True,
            )
            self.assertFalse(pwf_blocked, f"Historical PWF source preflight blocked: {pwf_blocked[:10]}")

            # Explicitly require the just-rebuilt final PWF records for every
            # week; never substitute existing published Derived/App snapshots.
            twp = materialize_all_finalized(
                root, league_id="nfl-reise", require_pwf=True, write=False,
            )
            failed_parity = [
                (row["Season"], row["Week"], row.get("Reason"))
                for row in twp["Weeks"] if row["Status"] != "ready"
            ]
            unverified = [
                (row["Season"], row["Week"], row.get("PlayerWeekFantasyParity"))
                for row in twp["Weeks"]
                if (row.get("PlayerWeekFantasyParity") or {}).get("State") != "verified"
            ]
            print(
                f"#1061 downstream TWP strict PWF parity: "
                f"targets={twp['TargetCount']}, ready={twp['ReadyCount']}, "
                f"blocked={twp['BlockedCount']}, "
                f"unverified={len(unverified)}, blockers={failed_parity[:12]}, "
                f"unverified_sample={unverified[:5]}",
                flush=True,
            )
            self.assertEqual(twp["TargetCount"], len(targets))

            # ADR-064: provider-vs-canonical scoring divergences are accepted only as
            # exact, provenance-backed data-meta exceptions (no hard-wired players here).
            # Every blocker must be absent, every exception inside the finalized target
            # range must surface as an accepted-divergence week and nothing else may be
            # unverified; stale exceptions already fail inside the TWP reconciliation.
            policy = json.loads(
                (root / "data-meta/nfl-reise/scoring-divergences.json").read_text(encoding="utf-8")
            )
            target_weeks = {(year, week) for _, year, week in targets}
            expected_unverified = sorted(
                {
                    (rule["Season"], rule["Week"])
                    for rule in policy["Exceptions"]
                    if (rule["Season"], rule["Week"]) in target_weeks
                }
            )
            self.assertEqual(failed_parity, [], "Unexpected TWP blocker beyond documented exceptions")
            self.assertEqual(
                sorted((year, week) for year, week, _ in unverified), expected_unverified,
                "Unexpected weeks lack verified PWF parity",
            )
            for _year, _week, parity in unverified:
                self.assertEqual(parity["State"], "accepted-divergence")
            self.assertEqual(twp["ReadyCount"], len(targets))
            self.assertEqual(twp["BlockedCount"], 0)
            print(
                f"#1061 downstream acceptance classification: {twp['ReadyCount']}/{len(targets)} "
                f"TWP weeks ready, {len(unverified)} via audited data-meta divergence exceptions. "
                "No blanket waiver or Derived production publication.",
                flush=True,
            )



if __name__ == "__main__":
    unittest.main()
