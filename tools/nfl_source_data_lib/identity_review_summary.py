"""Read-only presentation of the existing NFL materializer identityWarnings result.

Relevance affects human attention, never canonical ownership or publication.
No source, generated output, or workflow state is read or written here.
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Mapping


def _plain(value: Any) -> str:
    # Provider evidence is untrusted text, not Markdown or Actions commands.
    return re.sub(r"[\x00-\x1f\x7f]", " ", str(value)).strip()


def _markdown(value: str) -> str:
    return re.sub(r"([\\`*_{}\[\]<>|])", r"\\\1", value)


def _annotation(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def identity_review_summary(
    warnings: Iterable[Mapping[str, Any]],
) -> tuple[list[str], list[str]]:
    """Return Job Summary lines and safe GitHub Actions warning annotations.

    Keep the legacy vanished-token warning. New decision-level cases appear
    exactly once, ordered by review priority, and are not mistaken for vanished
    tokens. Unknown or uncertified negative relevance must never hide a case.
    """
    summary: list[str] = []
    annotations: list[str] = []
    suspended: dict[str, Mapping[str, Any]] = {}
    for item in warnings:
        kind = item.get("Kind")
        decision = _plain(item.get("AdjudicationID") or "unknown decision")
        if kind == "reviewed-decision-suspended":
            # The materializer returns exactly one per decision. Conflicting
            # duplicate rows cannot silently suppress the more urgent witness.
            if decision in suspended and suspended[decision] != item:
                summary.append(f"- Identity review evidence inconsistent for {_markdown(decision)}")
                annotations.append("::warning title=Identity review evidence inconsistent::" + _annotation(decision))
            elif decision not in suspended:
                suspended[decision] = item
        elif kind == "new-secondary-provider-bridge-held":
            line = (f"New upstream bridge {_plain(item.get('Provider'))}/{_plain(item.get('ExternalID'))} "
                    f"held against GSIS {_plain(item.get('GSIS'))}; existing owners "
                    f"{_plain(item.get('ClaimedCanonicalPlayerID'))} and "
                    f"{_plain(item.get('RetainedCanonicalPlayerID'))} retained")
            summary.append(f"- Identity review: {_markdown(line)}")
            annotations.append("::warning title=New identity bridge held::" + _annotation(line))
        elif kind == "reviewed-secondary-token-held":
            line = (f"{decision}: disputed current secondary token "
                    f"{_plain(item.get('Provider'))}/{_plain(item.get('ExternalID'))} held; "
                    f"previous target={_plain(item.get('CanonicalPlayerID'))}; independent effects retained")
            summary.append(f"- Identity review: {_markdown(line)}")
            annotations.append("::warning title=Reviewed secondary identity token held::" + _annotation(line))
        elif kind == "reviewed-token-vanished-upstream":
            line = (f"{decision}: reviewed token "
                    f"{_plain(item.get('Provider'))} {_plain(item.get('ExternalID'))} no longer reported upstream")
            summary.append(f"- Identity warning: {_markdown(line)}")
            annotations.append("::warning title=Reviewed identity token vanished::" + _annotation(line))
        else:
            line = f"{decision}: unrecognized identity warning kind {_plain(kind)}"
            summary.append(f"- Identity warning: {_markdown(line)}")
            annotations.append("::warning title=Unrecognized identity warning::" + _annotation(line))

    def classification(item):
        evidence = item.get("ReviewRelevance") or {}
        value = evidence.get("Classification")
        if value in ("R1", "R2"):
            return value
        if value == "R3" and evidence.get("CoverageVerified") is True:
            return value
        return "unknown"

    if suspended:
        order = {"R1": 0, "unknown": 1, "R2": 2, "R3": 3}
        rows = sorted(suspended.items(), key=lambda row: (order[classification(row[1])], row[0]))
        counts = {key: sum(classification(item) == key for _, item in rows) for key in order}
        summary.append("- Suspended reviewed decisions: " + ", ".join(f"{key}={counts[key]}" for key in order))
        for decision, item in rows:
            evidence = item.get("ReviewRelevance") or {}
            relevance = classification(item)
            reason = _plain(item.get("Reason") or "unspecified")
            ids = ", ".join(sorted({_plain(cid) for cid in item.get("AffectedCanonicalPlayerIDs") or []}))
            line = f"{decision}: {reason}; relevance={relevance}; affected IDs={ids or 'unknown'}"
            if item.get("Provider") and item.get("ExternalID"):
                line += f"; token={_plain(item['Provider'])}/{_plain(item['ExternalID'])}"
            observed = evidence.get("ObservedClassification")
            if observed and observed != relevance:
                line += f"; observed={_plain(observed)}"
            if evidence.get("CoverageVerified") is not True:
                line += "; league coverage/freshness not certified"
            issues = evidence.get("EvidenceIssues") or []
            if issues:
                paths = sorted({_plain(issue.get("Path") or "unknown") for issue in issues})
                line += "; incomplete review evidence=" + ", ".join(paths)
            summary.append(f"- Identity review: {_markdown(line)}")
            if relevance in ("R1", "unknown"):
                annotations.append("::warning title=Reviewed identity decision suspended::" + _annotation(line))
    return summary, annotations
