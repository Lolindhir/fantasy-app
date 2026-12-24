# NFL Source publication helpers, legacy behavior (Issue #1618 M2b.3).
# Source once before the retry loop; do not enable new routes or alter the
# existing guards/counters here. The workflow retains publication ownership.

# #1618 M3b/M4: the Combine and Draft families live under data-canonical/nfl/<family>/<year>.json.
# The write-set guards admit exactly this path shape, only in the full scope. A bash glob is
# not used because `*` would also match `/`; the anchored regex admits no subfolder, no
# non-year name and no embedded newline. tools/tests/test_nfl_source_publication_legacy.py
# pins the family to tools/canonical_routing.py.
canonical_combine_dir="data-canonical/nfl/combine"
canonical_draft_dir="data-canonical/nfl/draft"
canonical_snap_dir="data-canonical/nfl/snap-counts"
canonical_stats_dir="data-canonical/nfl/player-stats"
canonical_roster_dir="data-canonical/nfl/weekly-rosters"
canonical_fumble_dir="data-canonical/nfl/special-teams-fumble-events"
# #1618 M4a: the snap-counts and player-stats families are week partitioned: <season>/<week>.json, nothing else.
# #1618 M4b-2: the season-file families rosters, qbr-week and player-game-long-gains share the <year>.json shape.
canonical_season_rosters_dir="data-canonical/nfl/rosters"
canonical_qbr_dir="data-canonical/nfl/qbr-week"
canonical_long_gains_dir="data-canonical/nfl/player-game-long-gains"
canonical_schedules_dir="data-canonical/nfl/schedules"
canonical_finality_dir="data-canonical/nfl/game-finality"
canonical_odds_dir="data-canonical/nfl/schedule-odds"
canonical_schedule_pattern='^data-canonical/nfl/(schedules|game-finality|schedule-odds)/[0-9]{4}\.json$'
# #1618 M4c-1: participation joins the season-file shape; the team registry is one exact file; the
# injuries family is <year>/<week>.json plus manifest.json and is admitted per scope (see admitted_injury_path).
canonical_participation_dir="data-canonical/nfl/participation"
canonical_injuries_dir="data-canonical/nfl/injuries"
canonical_teams_file="data-canonical/nfl/teams.json"
# #1618 M4c-3: Sleeper platform snapshot and nflverse player profiles are two exact files admitted in the full scope.
canonical_sleeper_file="data-canonical/nfl/platform/sleeper/players.json"
canonical_profiles_file="data-canonical/nfl/player-profiles/nflverse.json"
# #1618 M4c-4: the materialized identity files are admitted in the full scope; the hand-maintained adjudications
# (and their .md) and the historical backfill in the same directory are deliberately NOT admitted (never written by a run).
canonical_identities_dir="data-canonical/nfl/identities"
canonical_identity_pattern='^data-canonical/nfl/identities/(players\.json|redirects\.json|provider-mappings/[A-Za-z0-9_-]+\.json)$'
canonical_injury_pattern='^data-canonical/nfl/injuries/([0-9]{4})/([0-9]{2}|manifest)\.json$'
canonical_combine_pattern='^data-canonical/nfl/((combine|draft|rosters|qbr-week|player-game-long-gains|participation)/[0-9]{4}|(snap-counts|player-stats|weekly-rosters|special-teams-fumble-events)/[0-9]{4}/[0-9]{2})\.json$'

clean_source_worktree() {
  git clean -fd -- data-source
  # Combine family only: an untracked canonical Combine file is removed, tracked bytes come from reset --hard.
  git clean -fd -- "$canonical_combine_dir"
  git clean -fd -- "$canonical_draft_dir"
  git clean -fd -- "$canonical_snap_dir"
  git clean -fd -- "$canonical_stats_dir"
  git clean -fd -- "$canonical_roster_dir"
  git clean -fd -- "$canonical_fumble_dir"
  git clean -fd -- "$canonical_season_rosters_dir"
  git clean -fd -- "$canonical_qbr_dir"
  git clean -fd -- "$canonical_long_gains_dir"
  git clean -fd -- "$canonical_schedules_dir"
  git clean -fd -- "$canonical_finality_dir"
  git clean -fd -- "$canonical_odds_dir"
  git clean -fd -- "$canonical_participation_dir"
  git clean -fd -- "$canonical_injuries_dir"
  git clean -fd -- data-canonical/nfl/platform data-canonical/nfl/player-profiles
  # Only the materialized part of the identities family; never the hand-maintained files next to it.
  git clean -fd -- "$canonical_identities_dir/provider-mappings"
}

# Scope-bound admission of the injuries family: full may write any season, the injuries scope only its own year.
admitted_injury_path() {
  local path="$1"
  [[ "$path" =~ $canonical_injury_pattern ]] || return 1
  case "${materialization_scope:-}" in
    full) return 0 ;;
    injuries) [[ -n "${injury_year:-}" && "${BASH_REMATCH[1]}" == "$injury_year" ]] ;;
    *) return 1 ;;
  esac
}

# Scope-bound admission of the schedule families (M4b-3): full writes all three, game-finality writes
# schedules + game-finality, schedule-odds writes only the odds; anything else is not admitted.
admitted_schedule_path() {
  local path="$1"
  [[ "$path" =~ $canonical_schedule_pattern ]] || return 1
  case "${materialization_scope:-}" in
    full) return 0 ;;
    game-finality) [[ "$path" == "$canonical_schedules_dir"/* || "$path" == "$canonical_finality_dir"/* ]] ;;
    schedule-odds) [[ "$path" == "$canonical_odds_dir"/* ]] ;;
    *) return 1 ;;
  esac
}

# NUL-safe list of changed paths (no renames, every untracked file); paths with newlines or
# unusual quoting cannot smuggle a name past the pattern checks.
changed_paths_nul() {
  git status --porcelain=v1 -z --no-renames --untracked-files=all | python3 -c '
import sys
for entry in sys.stdin.buffer.read().split(b"\0"):
    if entry:
        sys.stdout.buffer.write(entry[3:] + b"\0")
'
}

assert_source_data_only() {
  local path
  unexpected=()
  while IFS= read -r -d '' path; do
    if [[ "$path" == data-source/* ]]; then
      continue
    fi
    if [[ "${materialization_scope:-}" == "full" && "$path" =~ $canonical_combine_pattern ]]; then
      continue
    fi
    if admitted_schedule_path "$path" || admitted_injury_path "$path"; then
      continue
    fi
    if [[ "${materialization_scope:-}" == "full" && "$path" =~ $canonical_identity_pattern ]]; then
      continue
    fi
    if [[ "${materialization_scope:-}" == "full" && ( "$path" == "$canonical_teams_file" || "$path" == "$canonical_sleeper_file" || "$path" == "$canonical_profiles_file" ) ]]; then
      continue
    fi
    unexpected+=("$path")
  done < <(changed_paths_nul)
  if (( ${#unexpected[@]} > 0 )); then
    printf 'Unexpected changes outside data-source/ (full scope also allows %s and %s):\n' "$canonical_combine_dir/<year>.json" "$canonical_draft_dir/<year>.json" >&2
    printf '   and %s/<year>/<week>.json, %s/<year>/<week>.json, %s/<year>/<week>.json, %s/<year>/<week>.json\n' "$canonical_snap_dir" "$canonical_stats_dir" "$canonical_roster_dir" "$canonical_fumble_dir" >&2
    printf ' - %s\n' "${unexpected[@]}" >&2
    return 1
  fi
}

# Stage only data-source and the Combine family; verify the staged diff NUL-safely afterwards.
stage_canonical_write_set() {
  git add -- data-source
  if [[ "${materialization_scope:-}" == "full" ]]; then
    git add -- "$canonical_combine_dir"
    git add -- "$canonical_draft_dir"
    [[ -d "$canonical_snap_dir" ]] && git add -- "$canonical_snap_dir"
    [[ -d "$canonical_stats_dir" ]] && git add -- "$canonical_stats_dir"
    [[ -d "$canonical_roster_dir" ]] && git add -- "$canonical_roster_dir"
    [[ -d "$canonical_fumble_dir" ]] && git add -- "$canonical_fumble_dir"
    [[ -d "$canonical_season_rosters_dir" ]] && git add -- "$canonical_season_rosters_dir"
    [[ -d "$canonical_qbr_dir" ]] && git add -- "$canonical_qbr_dir"
    [[ -d "$canonical_long_gains_dir" ]] && git add -- "$canonical_long_gains_dir"
    [[ -d "$canonical_participation_dir" ]] && git add -- "$canonical_participation_dir"
    [[ -f "$canonical_teams_file" ]] && git add -- "$canonical_teams_file"
    [[ -f "$canonical_sleeper_file" ]] && git add -- "$canonical_sleeper_file"
    [[ -f "$canonical_profiles_file" ]] && git add -- "$canonical_profiles_file"
    [[ -f "$canonical_identities_dir/players.json" ]] && git add -- "$canonical_identities_dir/players.json"
    [[ -f "$canonical_identities_dir/redirects.json" ]] && git add -- "$canonical_identities_dir/redirects.json"
    # -A so a removed stale shard (and the legacy single file) is staged as well.
    [[ -d "$canonical_identities_dir/provider-mappings" ]] && git add -A -- "$canonical_identities_dir/provider-mappings"
  fi
  case "${materialization_scope:-}" in
    full|injuries) [[ -d "$canonical_injuries_dir" ]] && git add -- "$canonical_injuries_dir" ;;
  esac
  case "${materialization_scope:-}" in
    full|game-finality)
      [[ -d "$canonical_schedules_dir" ]] && git add -- "$canonical_schedules_dir"
      [[ -d "$canonical_finality_dir" ]] && git add -- "$canonical_finality_dir" ;;
  esac
  case "${materialization_scope:-}" in
    full|schedule-odds) [[ -d "$canonical_odds_dir" ]] && git add -- "$canonical_odds_dir" ;;
  esac
  local path
  while IFS= read -r -d '' path; do
    if [[ "$path" == data-source/* ]]; then
      continue
    fi
    if [[ "${materialization_scope:-}" == "full" && "$path" =~ $canonical_combine_pattern ]]; then
      continue
    fi
    if admitted_schedule_path "$path" || admitted_injury_path "$path"; then
      continue
    fi
    if [[ "${materialization_scope:-}" == "full" && "$path" =~ $canonical_identity_pattern ]]; then
      continue
    fi
    if [[ "${materialization_scope:-}" == "full" && ( "$path" == "$canonical_teams_file" || "$path" == "$canonical_sleeper_file" || "$path" == "$canonical_profiles_file" ) ]]; then
      continue
    fi
    echo "Unexpected staged path: $path" >&2
    return 1
  done < <(git diff --cached --name-only -z --no-renames)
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
      if [[ "$path" == data-canonical/nfl/schedules/* || "$path" == data-canonical/nfl/game-finality/* ]]; then
        continue
      fi
    elif [[ "$materialization_scope" == "schedule-odds" ]]; then
      if [[ "$path" == data-canonical/nfl/schedule-odds/* ]]; then
        continue
      fi
    elif [[ "$materialization_scope" == "injuries" ]]; then
      if admitted_injury_path "$path"; then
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
      data-canonical/nfl/identities/redirects.json|data-canonical/nfl/identities/players.json|data-canonical/nfl/identities/provider-mappings.json|data-canonical/nfl/identities/provider-mappings/*.json|data-source/audits/nfl-source-data-audit.json) ;;
      *) echo "Unexpected initial migration write: $path" >&2; return 1 ;;
    esac
  done <<< "$changes"
  if git diff --quiet HEAD -- data-canonical/nfl/identities/redirects.json; then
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
        "combineFilesChanged": 0,
        "auditChanged": False,
    }
# Detect V2 from the actual written ledger as well as the result, so
# omission of the candidate cannot silently fall back to the V1 guard.
# Preserve the legacy counter contract for V1; the V2 writer returns a
# validated candidate only after convergence.
if scope == "full":
    ledger_path = Path("data-canonical/nfl/identities/redirects.json")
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
