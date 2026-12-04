"""Read-only preflight for NFL player identity conflicts (Issue #1768).

Classifies the persisted conflict population in one run, without mutating any
canonical data and without network access. The report is machine readable and
only *proposes*: nothing here is applied; applying a proposal stays with the
existing adjudication contract and its human review.

Taxonomy (conservative; names alone are never join evidence):

  different-person-dob       two or more distinct non-null birth dates -> keep quarantine
  token-reuse-candidate      the people hold different values for the same provider
                             (one token cannot belong to both) -> keep quarantine, review
  same-person-split-proposal equal birth date, equal normalized name, compatible position
                             and no clashing provider IDs (a split, not a collision) -> proposal
  shell-involved             one side carries no birth date and at most one provider ID
  insufficient-evidence      everything else

Usage: python tools/nfl_identity_preflight.py [--repo-root .] [--output report.json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from data_roots import DATA_SOURCE_ROOT  # noqa: E402
from provider_mapping_store import load_provider_mappings  # noqa: E402

REPORT_VERSION = 1
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def normalize_name(value: str | None) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    parts = [p for p in re.sub(r"[^a-z0-9 ]", " ", text).split() if p not in SUFFIXES]
    return " ".join(parts)


def _ids(record: dict[str, Any]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for provider, value in (record.get("IDs") or {}).items():
        if value not in (None, ""):
            result.setdefault(provider, set()).add(str(value))
    for provider, values in (record.get("IDAliases") or {}).items():
        for value in values if isinstance(values, list) else [values]:
            if value not in (None, ""):
                result.setdefault(provider, set()).add(str(value))
    return result


def live_holders(records: list[dict[str, Any]], provider: str, external_id: str) -> int:
    """Number of competing identities that currently hold the token (ID or alias).

    A persisted conflict with fewer than two live holders is no live ambiguity any
    more; it is a candidate for re-derivation, never an automatic deletion.
    """

    count = 0
    for record in records:
        if str(external_id) in _ids(record).get(provider, set()):
            count += 1
    return count


def classify(records: list[dict[str, Any]], conflict_provider: str) -> tuple[str, list[str]]:
    """Return (class, reasons) for the identity records competing for one token."""

    dobs = {r.get("BirthDate") for r in records if r.get("BirthDate")}
    if len(dobs) > 1:
        return "different-person-dob", [f"distinct birth dates {sorted(dobs)}"]

    id_maps = [_ids(r) for r in records]
    clashing = []
    for provider in sorted({p for m in id_maps for p in m}):
        if provider == conflict_provider:
            continue
        held = [m[provider] for m in id_maps if provider in m]
        # Two records that both hold values of one provider but share none of them
        # are different people for that provider: one token cannot belong to both.
        if len(held) > 1 and not set.intersection(*held):
            clashing.append(provider)
    if clashing:
        return "token-reuse-candidate", [f"disjoint values for provider(s) {clashing}"]

    shell = [
        r for r in records
        if not r.get("BirthDate") and sum(1 for v in _ids(r).values() if v) <= 1
    ]
    names = {normalize_name(r.get("Name")) for r in records}
    positions = {r.get("Position") for r in records if r.get("Position")}
    if shell:
        return "shell-involved", [f"{len(shell)} record(s) without birth date and at most one provider ID"]
    if len(dobs) == 1 and len(names) == 1 and "" not in names and len(positions) <= 1:
        return (
            "same-person-split-proposal",
            ["equal birth date, equal normalized name, compatible position, no clashing provider IDs"],
        )
    return "insufficient-evidence", ["birth date, name or position evidence does not align"]


def build_report(repo_root: Path) -> dict[str, Any]:
    payload = load_provider_mappings(repo_root) or {}
    identities = json.loads(
        (Path(repo_root) / DATA_SOURCE_ROOT / "nfl/identities/players.json").read_text(encoding="utf-8")
    )
    by_id = {r["CanonicalPlayerID"]: r for r in identities.get("Players", [])}

    items: list[dict[str, Any]] = []
    for conflict in payload.get("Conflicts", []):
        cids = list(conflict.get("CanonicalPlayerIDs") or [])
        records = [by_id[c] for c in cids if c in by_id]
        if len(records) < 2:
            cls, reasons = "insufficient-evidence", ["fewer than two resolvable identity records"]
        else:
            cls, reasons = classify(records, str(conflict.get("Provider")))
        live = live_holders(records, str(conflict.get("Provider")), str(conflict.get("ExternalID")))
        items.append(
            {
                "LiveHolders": live,
                "Provider": conflict.get("Provider"),
                "ExternalID": conflict.get("ExternalID"),
                "CanonicalPlayerIDs": cids,
                "Seasons": [conflict.get("FirstObservedSeason"), conflict.get("LastObservedSeason")],
                "Class": cls,
                "Reasons": reasons,
            }
        )
    classes = Counter(i["Class"] for i in items)
    liveness = Counter("live-ambiguity" if i["LiveHolders"] >= 2 else "rederive-candidate" for i in items)
    by_provider = Counter((str(i["Provider"]), i["Class"]) for i in items)
    total = len(items)
    return {
        "ReportVersion": REPORT_VERSION,
        "ReadOnly": True,
        "Total": total,
        "ByClass": dict(classes),
        "ByLiveness": dict(liveness),
        "ByProviderAndClass": {f"{p}|{c}": n for (p, c), n in sorted(by_provider.items())},
        "ProposalShare": round(classes.get("same-person-split-proposal", 0) / total, 4) if total else 0.0,
        "Note": "Proposals are never applied automatically; applying needs the adjudication review.",
        "Items": items,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    report = build_report(Path(args.repo_root))
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("Total", "ByClass", "ByLiveness", "ProposalShare")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
