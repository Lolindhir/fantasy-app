"""Read-only shadow comparison: persisted provider conflicts vs. conflicts re-derived from today's claims (Issue #1768).

Nothing is written to canonical data. The report only shows what a "re-derive every run"
producer would change, so the impact can be approved before any producer persists it.

Categories (current-season conflicts, LastObservedSeason == observation season):
  stays       token is still ambiguous with the same competing identities
  changed     token is still ambiguous but the competing identity set differs
  disappears  persisted conflict that today's claims no longer reproduce
  new         derived conflict that is not persisted yet
Historical conflicts (LastObservedSeason < observation season) are never changed; the report
only counts whether today's evidence still reproduces them.

Usage: python tools/nfl_identity_conflict_shadow.py [--repo-root .] [--output report.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import canonical_routing
from data_roots import DATA_SOURCE_ROOT, league_source_dir  # noqa: E402
from nfl_identity_preflight import live_holders  # noqa: E402
from provider_mapping_store import load_provider_mappings  # noqa: E402

REPORT_VERSION = 2


def _token(item: dict[str, Any]) -> tuple[str, str]:
    return str(item["Provider"]), str(item["ExternalID"])


def _league_roster_tokens(root: Path) -> set[str]:
    tokens: set[str] = set()
    for path in (league_source_dir(root)).glob("*/seasons/*/rosters.json"):
        for roster in json.loads(path.read_text(encoding="utf-8-sig")):
            for key in ("Players", "Reserve", "Taxi", "Starters"):
                tokens.update(str(p) for p in roster.get(key) or [] if p)
    return tokens


def _adjudication_tokens(root: Path) -> set[tuple[str, str]]:
    path = canonical_routing.identities_path(root, "current-identity-adjudications.json")
    tokens: set[tuple[str, str]] = set()
    if not path.exists():
        return tokens
    for decision in json.loads(path.read_text(encoding="utf-8-sig")).get("Adjudications", []):
        for assignment in decision.get("ProviderAssignments") or []:
            tokens.add((assignment["Provider"], str(assignment["ExternalID"])))
        suppressed = decision.get("SuppressedUpstreamClaim")
        if suppressed:
            tokens.add((suppressed["Provider"], str(suppressed["ExternalID"])))
    return tokens


def build_shadow(repo_root: Path) -> dict[str, Any]:
    from nfl_source_data_lib import identity
    from nfl_source_data_lib.common import load_registry
    from nfl_source_data_lib.materialize import _observation_season

    root = Path(repo_root).resolve()
    season = _observation_season(root)
    datasets = {d.id: d for d in load_registry(root) if d.materialize}
    rebuilt, _, _, claims, builder_conflicts = identity.build_identities(root, datasets, season)
    # The payload builder adds conflicts of current claims against earlier-season mappings as
    # well. Derive with the persisted conflict list cleared, in memory only (nothing is written).
    from nfl_source_data_lib import provider_mappings as pm

    original_load = pm.load_provider_mappings

    def cleared(repo, default=None):
        payload = original_load(repo, default)
        return dict(payload or {}, Conflicts=[])

    pm.load_provider_mappings = cleared
    try:
        derived = pm.build_provider_mapping_payload(
            root, claims, [dict(c) for c in builder_conflicts], season
        )["Conflicts"]
    finally:
        pm.load_provider_mappings = original_load
    persisted = (load_provider_mappings(root) or {}).get("Conflicts", [])

    derived_by: dict[tuple[str, str], dict[str, Any]] = {}
    for conflict in derived:
        merged = derived_by.setdefault(_token(conflict), dict(conflict, CanonicalPlayerIDs=[]))
        merged["CanonicalPlayerIDs"] = sorted(set(merged["CanonicalPlayerIDs"]) | set(conflict["CanonicalPlayerIDs"]))
    persisted_by: dict[tuple[str, str], dict[str, Any]] = {}
    for conflict in persisted:
        # The persisted list can hold several pairwise entries per token; merge them per token.
        merged = persisted_by.setdefault(_token(conflict), dict(conflict, CanonicalPlayerIDs=[]))
        merged["CanonicalPlayerIDs"] = sorted(set(merged["CanonicalPlayerIDs"]) | set(conflict["CanonicalPlayerIDs"]))
        merged["LastObservedSeason"] = max(merged.get("LastObservedSeason") or 0, conflict.get("LastObservedSeason") or 0)
        merged["FirstObservedSeason"] = min(merged.get("FirstObservedSeason") or 9999, conflict.get("FirstObservedSeason") or 9999)
    empty_ids = {str(r["CanonicalPlayerID"]) for r in rebuilt if not (r.get("IDs") or {})}
    roster_tokens = _league_roster_tokens(root)
    adjudicated = _adjudication_tokens(root)

    def annotate(item: dict[str, Any], category: str, source: dict[str, Any] | None) -> dict[str, Any]:
        provider, external = _token(item)
        token_holders = live_holders(rebuilt, provider, external)
        live_parties = sum(1 for cid in set(item.get("CanonicalPlayerIDs") or []) if cid not in empty_ids)
        return {
            "Category": category,
            "Provider": provider,
            "ExternalID": external,
            "CanonicalPlayerIDs": list(item.get("CanonicalPlayerIDs") or []),
            "DerivedCanonicalPlayerIDs": list((source or {}).get("CanonicalPlayerIDs") or []),
            "Seasons": [item.get("FirstObservedSeason"), item.get("LastObservedSeason")],
            # TokenHolder: identities that carry the token in IDs/IDAliases (P1 definition, relevant for H1).
            "TokenHolders": token_holders,
            # LiveParty: competing identities that are not empty shells (decides "real conflict yes/no").
            "LiveParties": live_parties,
            "ShellOnly": live_parties <= 1 and live_parties < len(set(item.get("CanonicalPlayerIDs") or [])),
            "OnLeagueRoster": provider == "Sleeper" and external in roster_tokens,
            "InAdjudication": (provider, external) in adjudicated,
        }

    items: list[dict[str, Any]] = []
    for token, conflict in persisted_by.items():
        current = conflict.get("LastObservedSeason") == season
        reproduced = derived_by.get(token)
        if current:
            if reproduced is None:
                category = "disappears"
            elif set(reproduced["CanonicalPlayerIDs"]) == set(conflict["CanonicalPlayerIDs"]):
                category = "stays"
            else:
                category = "changed"
        else:
            category = "historical-reproduced" if reproduced is not None else "historical-not-reproduced"
        items.append(annotate(conflict, category, reproduced))
    for token, conflict in derived_by.items():
        if token not in persisted_by:
            items.append(annotate(conflict, "new", conflict))

    by_category = Counter(i["Category"] for i in items)
    disappearing = [i for i in items if i["Category"] == "disappears"]
    return {
        "ReportVersion": REPORT_VERSION,
        "ReadOnly": True,
        "ObservationSeason": season,
        "PersistedEntries": len(persisted),
        "PersistedTokens": len(persisted_by),
        "DerivedTotal": len(derived),
        "ByCategory": dict(by_category),
        "DisappearingByTokenHolders": dict(Counter(i["TokenHolders"] for i in disappearing)),
        "ByCategoryShellOnly": dict(Counter(i["Category"] for i in items if i["ShellOnly"])),
        "ByCategoryRealConflict": dict(Counter(i["Category"] for i in items if not i["ShellOnly"])),
        "DisappearingOnLeagueRoster": sum(1 for i in disappearing if i["OnLeagueRoster"]),
        "DisappearingInAdjudication": sum(1 for i in disappearing if i["InAdjudication"]),
        "DisappearingByProvider": dict(Counter(i["Provider"] for i in disappearing)),
        "ZeroHolderConflicts": [i for i in items if i["TokenHolders"] == 0],
        "Items": items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    report = build_shadow(Path(args.repo_root))
    if args.output:
        Path(args.output).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    summary = {k: v for k, v in report.items() if k not in ("Items", "ZeroHolderConflicts")}
    summary["ZeroHolderCount"] = len(report["ZeroHolderConflicts"])
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
