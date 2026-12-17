# NFL Source publication helpers, legacy behavior (Issue #1618 M2b.3).
# Source once before the retry loop; do not enable new routes or alter the
# existing guards/counters here. The workflow retains publication ownership.

clean_source_worktree() {
  git clean -fd -- data-source
}

assert_source_data_only() {
  mapfile -t changed < <(git status --porcelain=v1 | sed -E 's/^.. //')
  unexpected=()
  for path in "${changed[@]}"; do
    if [[ "$path" != data-source/* ]]; then
      unexpected+=("$path")
    fi
  done
  if (( ${#unexpected[@]} > 0 )); then
    printf 'Unexpected changes outside data-source/:\n' >&2
    printf ' - %s\n' "${unexpected[@]}" >&2
    return 1
  fi
}

assert_scoped_raw_write_set() {
  if [[ "$materialization_scope" != "injuries" ]]; then
    return 0
  fi
  mapfile -t changed < <(git status --porcelain=v1 --untracked-files=all | sed -E 's/^.. //')
  unexpected=()
  for path in "${changed[@]}"; do
    if [[ "$path" == "data-source/providers/nflverse/injuries/raw-${injury_year}.csv" ||
          "$path" == "data-source/providers/nflverse/injuries/metadata-${injury_year}.json" ||
          "$path" == "$failure_diagnostic_file" ]]; then
      continue
    fi
    unexpected+=("$path")
  done
  if (( ${#unexpected[@]} > 0 )); then
    printf 'Scoped injury Raw sync touched unexpected paths:\\n' >&2
    printf ' - %s\\n' "${unexpected[@]}" >&2
    return 1
  fi
}

assert_scoped_canonical_write_set() {
  if [[ "$materialization_scope" == "full" ]]; then
    return 0
  fi
  mapfile -t changed < <(git status --porcelain=v1 --untracked-files=all | sed -E 's/^.. //')
  unexpected=()
  for path in "${changed[@]}"; do
    if [[ "$materialization_scope" == "game-finality" ]]; then
      if [[ "$path" == data-source/nfl/schedules/* || "$path" == data-source/nfl/game-finality/* ]]; then
        continue
      fi
    elif [[ "$materialization_scope" == "schedule-odds" ]]; then
      if [[ "$path" == data-source/nfl/schedule-odds/* ]]; then
        continue
      fi
    elif [[ "$materialization_scope" == "injuries" ]]; then
      if [[ "$path" == data-source/nfl/injuries/"$injury_year"/* ]]; then
        continue
      fi
    fi
    if [[ "$path" == "$failure_diagnostic_file" ]]; then
      continue
    fi
    unexpected+=("$path")
  done
  if (( ${#unexpected[@]} > 0 )); then
    printf 'Scoped %s materialization touched unexpected paths:\n' "$materialization_scope" >&2
    printf ' - %s\n' "${unexpected[@]}" >&2
    return 1
  fi
}

require_reviewed_migration_request() {
  if [[ "${GITHUB_EVENT_NAME:-}" != "workflow_dispatch" || "${GITHUB_REF:-}" != "refs/heads/main" ||
        "$materialization_scope" != "full" || -n "${DATASET:-}${SEASON:-}${EXPECTED_INJURY_SHA256:-}" ||
        "${FORCE:-false}" == "true" || "${INJURY_HISTORY_DUE:-false}" == "true" ||
        "${HISTORICAL_BACKFILL_LIMIT:-12}" != "0" || -z "${REVIEWED_MIGRATION_EVIDENCE:-}" ||
        ! "${REVIEWED_MIGRATION_APPROVED_SHA256:-}" =~ ^[0-9a-f]{64}$ ||
        ! "${REVIEWED_MIGRATION_OUTPUT_SHA256:-}" =~ ^[0-9a-f]{64}$ ]]; then
    echo "Reviewed migration requires manual main/full, no filters, force, intake or backfill, and both approved digests." >&2
    return 2
  fi
}

require_reviewed_migration_basis() {
  local approved="$1" latest="$2"
  shift 2
  if ! [[ "$approved" =~ ^[0-9a-f]{40}$ ]] ||
     ! git merge-base --is-ancestor "$approved" "$latest" ||
     ! git diff --quiet "$approved" "$latest" -- "$@"; then
    echo "Approved migration basis is not an unchanged protected ancestor of main." >&2
    return 2
  fi
}

# Reuse the exact inventory gate after the mandatory audit and on every
# successfully rebased migration commit, never on an ordinary Source sync.
assert_reviewed_migration_output_digest() {
  PYTHONPATH=tools python3 -c 'from pathlib import Path; import sys; from nfl_source_data_lib.reviewed_migration_admission import assert_approved_migration_output; assert_approved_migration_output(Path.cwd(), sys.argv[1])' "$REVIEWED_MIGRATION_OUTPUT_SHA256"
}

assert_reviewed_migration_write_set() {
  local path changes
  changes="$(git diff --name-only --no-renames HEAD --)" || return 1
  if [[ -n "$(git ls-files --others --exclude-standard)" ]]; then
    echo "Initial migration must not create untracked files." >&2
    return 1
  fi
  while IFS= read -r path; do
    case "$path" in
      data-source/nfl/identities/redirects.json|data-source/nfl/identities/players.json|data-source/nfl/identities/provider-mappings.json|data-source/nfl/identities/provider-mappings/*.json|data-source/audits/nfl-source-data-audit.json) ;;
      *) echo "Unexpected initial migration write: $path" >&2; return 1 ;;
    esac
  done <<< "$changes"
  if git diff --quiet HEAD -- data-source/nfl/identities/redirects.json; then
    echo "Initial migration must change the persisted redirect ledger." >&2
    return 1
  fi
}

assert_semantic_noop() {
  python - "$@" <<'PY'
import json
import sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
scope = sys.argv[2]
if scope == "game-finality":
    expected = {
        "scheduleFilesChanged": 0,
        "scheduleChangedPaths": [],
        "gameFinalityFilesChanged": 0,
        "gameFinalityChangedPaths": [],
    }
elif scope == "schedule-odds":
    expected = {
        "oddsFilesChanged": 0,
        "oddsChangedPaths": [],
    }
elif scope == "injuries":
    expected = {
        "injuryCanonicalFilesChanged": 0,
        "injuryCanonicalChangedPaths": [],
        "injuryObsoleteRequiresReview": [],
    }
else:
    expected = {
        "identityChanged": False,
        "providerMappingsChanged": False,
        "draftFilesChanged": 0,
        "auditChanged": False,
    }
# Detect V2 from the actual written ledger as well as the result, so
# omission of the candidate cannot silently fall back to the V1 guard.
# Preserve the legacy counter contract for V1; the V2 writer returns a
# validated candidate only after convergence.
if scope == "full":
    ledger_path = Path("data-source/nfl/identities/redirects.json")
    ledger = json.loads(ledger_path.read_text(encoding="utf-8")) if ledger_path.is_file() else None
    v2 = isinstance(ledger, dict) and type(ledger.get("SchemaVersion")) is int and ledger["SchemaVersion"] == 2
    # Full production callers explicitly require their expected version,
    # independently of the returned and persisted documents.
    # Legacy test callers may omit this pin.
    expected_schema = sys.argv[4] if len(sys.argv) >= 5 else None
    if expected_schema not in (None, "1", "2"):
        raise SystemExit("Semantic no-op verification failed: unsupported expected ledger schema")
    if expected_schema == "2" and not v2:
        raise SystemExit("Semantic no-op verification failed: expected V2 ledger schema")
    if expected_schema == "1" and (
        not isinstance(ledger, dict) or type(ledger.get("SchemaVersion")) is not int
        or ledger["SchemaVersion"] != 1 or "ReviewedMergeReceipts" in ledger
        or "reviewedLedgerCandidate" in result
    ):
        raise SystemExit("Semantic no-op verification failed: expected V1 ledger schema")
    if v2 or "reviewedLedgerCandidate" in result:
        if not v2 or result.get("reviewedLedgerCandidate") != ledger:
            raise SystemExit("Semantic no-op verification failed: missing or mismatched V2 ledger candidate")
        expected.update(
            redirectLedgerChanged=False, combineFilesChanged=0,
            phase1FilesChanged=0, converged=True,
        )
        if len(sys.argv) >= 4:
            first = json.loads(Path(sys.argv[3]).read_text(encoding="utf-8"))
            if (not isinstance(first.get("identityWarnings"), list)
                    or first["identityWarnings"] != result.get("identityWarnings")):
                raise SystemExit("Semantic no-op verification failed: V2 identity warning parity")
actual = {key: result.get(key) for key in expected}
if actual != expected:
    raise SystemExit(
        "Semantic no-op verification failed: "
        + json.dumps({"scope": scope, "expected": expected, "actual": actual}, sort_keys=True)
    )
PY
}
