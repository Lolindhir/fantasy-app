"""Read-only shadow report of the duplicate pair recognizer (Issue #1768). Writes nothing to data.

Usage: python tools/nfl_identity_pair_shadow.py [--repo-root .] [--output report.json]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import canonical_routing
from data_roots import DATA_SOURCE_ROOT  # noqa: E402
from tools.nfl_source_data_lib.pair_recognizer import recognize_pairs  # noqa: E402


def build_report(repo_root: Path) -> dict:
    payload = json.loads((canonical_routing.identities_path(repo_root, "players.json")).read_text(encoding="utf-8-sig"))
    records = payload["Players"] if isinstance(payload, dict) else payload
    by_id = {str(r["CanonicalPlayerID"]): r for r in records}
    result = recognize_pairs(records)
    positions = Counter(
        by_id[p["DuplicateCanonicalPlayerID"]].get("Position") == by_id[p["TargetCanonicalPlayerID"]].get("Position")
        for p in result["Pairs"]
    )
    return {
        "ReportVersion": 1,
        "ReadOnly": True,
        "PairCount": len(result["Pairs"]),
        "AmbiguousCount": len(result["Ambiguous"]),
        "SamePosition": positions[True],
        "DifferentPosition": positions[False],
        "DuplicateIdCountDistribution": dict(sorted(Counter(
            len(by_id[p["DuplicateCanonicalPlayerID"]].get("IDs") or {}) for p in result["Pairs"]).items())),
        **result,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", default=".")
    parser.add_argument("--output")
    args = parser.parse_args()
    report = build_report(Path(args.repo_root))
    text = json.dumps(report, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("Pairs",)}, indent=2)[:1500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
