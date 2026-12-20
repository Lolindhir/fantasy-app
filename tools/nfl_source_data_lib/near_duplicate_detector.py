"""Detector (report only, never merges) for near-duplicate identity pairs (Issue #1768).

The reviewed pair rule needs equal normalized name and equal birth date. Real duplicates can differ
by a name suffix ("Jr.") or one birth date field. Such pairs are never merged automatically; this
detector lists them every run so a human decides (reviewed ``confirmed-canonical-duplicate-merge``).

A pair is reported when ALL hold: name without suffix equal, same position, same franchise (team
aliases from the canonical team registry), overlapping observation seasons, no contradicting provider
key, both birth dates present, not an exact name+birth-date match (that is the pair rule's domain),
and at least one side relevant (computed per run from league rosters and the NFL roster). Pairs that
involve an already decided (redirected) identity are excluded. Pure function, no I/O.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Iterable, Mapping

from .current_identity_adjudications import normalize_person_name

_SUFFIXES = frozenset({"jr", "sr", "ii", "iii", "iv", "v"})


def name_without_suffix(name: Any) -> str:
    tokens = [t for t in re.split(r"\s+", str(name or "").strip()) if t]
    if len(tokens) > 1 and re.sub(r"[^a-z]", "", tokens[-1].lower()) in _SUFFIXES:
        tokens = tokens[:-1]
    return normalize_person_name(" ".join(tokens))


def franchise_lookup(teams: Iterable[Mapping[str, Any]]) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for team in teams:
        abbr = str(team.get("TeamAbbr") or "").strip()
        if not abbr:
            continue
        for value in [abbr, *(team.get("Aliases") or [])]:
            lookup[str(value).strip().upper()] = abbr
    return lookup


def observed_seasons(mappings: Iterable[Mapping[str, Any]]) -> dict[str, tuple[int, int]]:
    spans: dict[str, tuple[int, int]] = {}
    for mapping in mappings:
        first, last = mapping.get("FirstObservedSeason"), mapping.get("LastObservedSeason")
        owner = mapping.get("CanonicalPlayerID")
        if owner is None or first is None or last is None:
            continue
        lo, hi = spans.get(str(owner), (int(first), int(last)))
        spans[str(owner)] = (min(lo, int(first)), max(hi, int(last)))
    return spans


def _contradict(a: Mapping[str, Any], b: Mapping[str, Any]) -> bool:
    for provider in set(a) & set(b):
        left = {str(v) for v in ([a[provider]] if isinstance(a[provider], str) else a[provider]) if v}
        right = {str(v) for v in ([b[provider]] if isinstance(b[provider], str) else b[provider]) if v}
        if left and right and left.isdisjoint(right):
            return True
    return False


def detect_near_duplicates(
    records: list[dict[str, Any]],
    *,
    seasons: Mapping[str, tuple[int, int]],
    relevant_ids: set[str],
    franchises: Mapping[str, str],
    decided_ids: set[str],
) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        cid = str(record["CanonicalPlayerID"])
        if cid in decided_ids or not record.get("BirthDate") or not record.get("Name") or not record.get("Position"):
            continue
        groups[(name_without_suffix(record["Name"]), str(record["Position"]))].append(record)
    found: list[dict[str, Any]] = []
    for (name, position), members in sorted(groups.items()):
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                ida, idb = str(a["CanonicalPlayerID"]), str(b["CanonicalPlayerID"])
                if normalize_person_name(a["Name"]) == normalize_person_name(b["Name"]) and a["BirthDate"] == b["BirthDate"]:
                    continue
                fa = franchises.get(str(a.get("LatestTeam") or "").strip().upper())
                fb = franchises.get(str(b.get("LatestTeam") or "").strip().upper())
                if not fa or fa != fb:
                    continue
                sa, sb = seasons.get(ida), seasons.get(idb)
                if not sa or not sb or sa[0] > sb[1] or sb[0] > sa[1]:
                    continue
                if _contradict(a.get("IDs") or {}, b.get("IDs") or {}):
                    continue
                if not ({ida, idb} & relevant_ids):
                    continue
                pair = sorted((a, b), key=lambda r: (not (r.get("IDs") or {}).get("GSIS"), str(r["CanonicalPlayerID"])))
                found.append({
                    "Name": name, "Position": position, "Franchise": fa,
                    "Records": [
                        {"CanonicalPlayerID": str(r["CanonicalPlayerID"]), "Name": r["Name"], "BirthDate": r["BirthDate"],
                         "IDs": dict(r.get("IDs") or {}), "Relevant": str(r["CanonicalPlayerID"]) in relevant_ids}
                        for r in pair
                    ],
                })
    return found
