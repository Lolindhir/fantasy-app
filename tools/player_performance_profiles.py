"""Demand catalogue and scratch orchestration for ADR-125 PlayerPerformance.

The catalogue describes configured profile demand, not publication readiness.
Identical scoring fingerprints share NFL season partitions, but not league cuts.
"""
from __future__ import annotations

from dataclasses import dataclass
import argparse
import json
import os
from pathlib import Path
import tempfile
from time import perf_counter

import players_league_scoring as scoring
from data_roots import DATA_DERIVED_ROOT, data_derived_dir
from league_standings_sources import manifest as league_manifest, manifest_seasons, current_season
from player_week_fantasy import build_scoring_profile_identity, SCORING_FINGERPRINT_VERSION
from derived_data_lib.player_performance_product import (
    CONTRACT_VERSION, CONTRACT_REVISION, PRODUCT, Identity, Reader, read_view, profile_directory, _json, _read_index,
)
from player_performance_sources import build_season, verify_revision, validate_target, write_candidate


@dataclass(frozen=True)
class Profile:
    season: int
    settings_hash: str
    last_league_week: int
    final_scored_week: int


@dataclass(frozen=True)
class Catalogue:
    league_id: str
    current_season: int
    profiles: tuple[Profile, ...]

    def __post_init__(self):
        years = [p.season for p in self.profiles]
        if (not years or years != sorted(set(years)) or type(self.current_season) is not int
                or self.current_season != years[-1]):
            raise ValueError("Invalid manifest profile season inventory")
        for p in self.profiles:
            Identity(self.league_id, p.settings_hash, p.season)
            if (type(p.last_league_week) is not int or type(p.final_scored_week) is not int
                    or not 1 <= p.last_league_week <= 18
                    or not 0 <= p.final_scored_week <= p.last_league_week):
                raise ValueError("Invalid configured league window")

    def profile(self, season: int) -> Profile:
        if type(season) is not int:
            raise ValueError("Invalid profile season")
        found = next((p for p in self.profiles if p.season == season), None)
        if found is None:
            raise ValueError("Unconfigured scoring profile season")
        return found

    def windows(self, p: Profile) -> dict[int, int]:
        # Current league view follows StatsFinalWeek; prior NFL seasons requested
        # by both Salary and PreDraft use the requesting profile's league cap.
        return {year: (p.final_scored_week if year == p.season else p.last_league_week)
                for year in range(p.season - scoring.HISTORY_DEPTH, p.season + 1)}

    def requests(self, scope: str) -> dict[Identity, int]:
        """One representative scoring season per demanded physical identity."""
        if scope not in ("current", "all"):
            raise ValueError("Unsupported candidate scope")
        result = {}
        for profile in self.profiles:
            if scope == "current" and profile.season != self.current_season:
                continue
            for year in self.windows(profile):
                if scope == "current" and year != profile.season:
                    continue
                key = Identity(self.league_id, profile.settings_hash, year)
                result.setdefault(key, profile.season)
        return result

    def cutoffs(self, identity: Identity) -> tuple[int, ...]:
        if identity.league_id != self.league_id:
            raise ValueError("Cutoff league identity mismatch")
        return tuple(sorted({self.windows(p)[identity.nfl_season] for p in self.profiles
                             if p.settings_hash == identity.settings_hash
                             and identity.nfl_season in self.windows(p)}))

    def bytes(self) -> bytes:
        return _json({"Product": PRODUCT, "ContractVersion": CONTRACT_VERSION, "ContractRevision": CONTRACT_REVISION,
                      "CanonicalLeagueID": self.league_id, "CurrentLeagueSeason": self.current_season,
                      "FingerprintVersion": SCORING_FINGERPRINT_VERSION,
                      "HistoryDepth": scoring.HISTORY_DEPTH,
                      "Profiles": [{"ProfileSeason": p.season, "SettingsHash": p.settings_hash,
                                    "LastLeagueWeek": p.last_league_week, "FinalScoredWeek": p.final_scored_week,
                                    "Windows": [{"NFLSeason": year, "LeagueThroughWeek": cut}
                                                for year, cut in self.windows(p).items()]}
                                   for p in self.profiles]})


def discover(repo_root: Path, league_id: str) -> Catalogue:
    profile_directory(repo_root, league_id)  # validate league path segment before source reads
    manifest = league_manifest(repo_root, league_id)
    if manifest.get("CanonicalLeagueID") != league_id:
        raise ValueError("Canonical league manifest identity mismatch")
    profiles = []
    for season in manifest_seasons(manifest):
        settings = scoring.league_scoring_settings(repo_root, league_id, season)
        profile = build_scoring_profile_identity(league_id, season, settings)
        bounds = scoring.resolve_league_week_bounds(repo_root, league_id, season)
        profiles.append(Profile(season, profile["SettingsHash"], bounds["LastLeagueWeek"],
                                bounds["FinalScoredWeek"]))
    return Catalogue(league_id, current_season(manifest), tuple(profiles))


def read_catalogue(derived_root: Path, league_id: str) -> Catalogue:
    raw = (profile_directory(derived_root, league_id) / "profiles.json").read_bytes()
    data = json.loads(raw)
    if (not isinstance(data, dict) or data.get("CanonicalLeagueID") != league_id
            or not isinstance(data.get("Profiles"), list)):
        raise ValueError("Catalogue identity mismatch")
    catalog = Catalogue(league_id, data["CurrentLeagueSeason"], tuple(
        Profile(p["ProfileSeason"], p["SettingsHash"], p["LastLeagueWeek"], p["FinalScoredWeek"])
        for p in data["Profiles"]))
    if catalog.bytes() != raw:
        raise ValueError("Catalogue schema, fingerprint version or demand mismatch")
    return catalog


def _resolve_window(derived_root: Path, league_id: str, profile_season: int, nfl_season: int,
                    expected_settings_hash: str) -> tuple[Identity, int]:
    catalogue = read_catalogue(derived_root, league_id)
    profile = catalogue.profile(profile_season)
    if profile.settings_hash != expected_settings_hash:
        raise ValueError("Configured profile hash mismatch")
    demand = catalogue.windows(profile)
    if type(nfl_season) is not int or nfl_season not in demand:
        raise ValueError("NFL season outside configured profile demand")
    return Identity(league_id, expected_settings_hash, nfl_season), demand[nfl_season]


def open_league_window(derived_root: Path, league_id: str, profile_season: int, nfl_season: int,
                       *, expected_settings_hash: str) -> Reader:
    """Open exact configured cutoff via verified weekly shards."""
    identity, cutoff = _resolve_window(derived_root, league_id, profile_season, nfl_season,
                                       expected_settings_hash)
    return Reader(derived_root, identity, cutoff)


def open_league_view(derived_root: Path, league_id: str, profile_season: int, nfl_season: int,
                     *, expected_settings_hash: str) -> dict:
    """Open exact configured compact view; no arbitrary or nearest-cut fallback."""
    identity, cutoff = _resolve_window(derived_root, league_id, profile_season, nfl_season,
                                       expected_settings_hash)
    return read_view(derived_root, identity, cutoff)


def materialize_scratch(repo_root: Path, out_root: Path, league_id: str, scope: str, *,
                        availability_root: Path | None = None) -> dict:
    repo, out = repo_root.resolve(), out_root.resolve()
    if out == repo or repo in out.parents or out in repo.parents:
        raise ValueError("Scratch root must be separate from the repository")
    return materialize_product(repo, out, [league_id], scope, availability_root=availability_root)[0]


@dataclass(frozen=True)
class PreparedLeague:
    catalogue: Catalogue
    candidates: tuple
    path: Path
    raw: bytes


def prepare_league(repo: Path, out: Path, league_id: str, scope: str, *,
                   availability_root: Path | None = None, reuse: bool = True) -> PreparedLeague:
    catalogue = discover(repo, league_id)
    path = profile_directory(out, league_id) / "profiles.json"
    if path.resolve() != path:
        raise ValueError("Symlink in catalogue path")
    if scope == "current" and out == data_derived_dir(repo):
        try:
            existing = read_catalogue(out, league_id)
            if set(catalogue.requests("all")) - set(existing.requests("all")):
                raise ValueError("New profile demand requires full rebuild")
            current = catalogue.requests("current")
            for identity in catalogue.requests("all"):
                index = _read_index(identity.path(out), identity)
                # Full prior corrected publication must be coherent. Validate
                # index-bound shard/view bytes and revision, not just filenames
                # or corrected headers. Current build will verify source reuse.
                Reader(out, identity, index["ThroughWeek"])
                for cut in index["Views"]["Cutoffs"]:
                    read_view(out, identity, cut)
                if identity not in current:
                    demanded = set(catalogue.cutoffs(identity))
                    available = {cut for cut in demanded if cut <= index["ThroughWeek"]}
                    unavailable = demanded - available
                    if (not available <= set(index["Views"]["Cutoffs"]) or
                            not unavailable <= set(index["Views"]["UnavailableCutoffs"])):
                        raise ValueError("New historical cutoff requires full rebuild")
        except (ValueError, KeyError, OSError) as exc:
            raise ValueError("PlayerPerformance requires corrected all-demand first publication before current refresh") from exc
    candidates = []
    for identity, profile_season in catalogue.requests(scope).items():
        start = perf_counter()
        candidate = build_season(repo, league_id, profile_season, identity.nfl_season,
                                 availability_root=availability_root, view_cutoffs=catalogue.cutoffs(identity),
                                 reuse_root=out if reuse else None)
        if candidate.identity != identity:
            raise ValueError("Scoring profile changed during candidate build")
        validate_target(out, candidate)
        candidates.append((candidate, profile_season, perf_counter() - start))
    return PreparedLeague(catalogue, tuple(candidates), path, catalogue.bytes())


def verify_prepared(repo: Path, plan: PreparedLeague, availability_root: Path | None) -> None:
    if discover(repo, plan.catalogue.league_id).bytes() != plan.raw:
        raise ValueError("League profile or window demand changed during candidate build")
    for candidate, profile_season, _ in plan.candidates:
        verify_revision(repo, candidate, profile_season, availability_root)


def restore_availability(repo: Path, target: Path, years: set[int]) -> None:
    """Rebuild the existing upstream owners in scratch from canonical Source only."""
    import canonical_routing
    from nfl_injuries_phase import plan_injury_phase
    from nfl_player_availability_materialize import materialize
    injury_root = canonical_routing.injuries_family_dir(repo, require=False)
    for year in sorted(years):
        if (injury_root / str(year)).exists():
            artifacts = plan_injury_phase(repo, year, "derived")
            name = f"{DATA_DERIVED_ROOT}/nfl-injuries/{year}.json"
            if set(artifacts) != {name}:
                raise ValueError("Unexpected Injury Derived restoration output")
            path = target / "nfl-injuries" / f"{year}.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(artifacts[name])
        materialize(repo, year, out_root=target, write=True)


def materialize_product(repo_root: Path, out_root: Path, leagues: list[str], scope: str, *,
                        availability_root: Path | None = None, check_only: bool = False,
                        reuse: bool = True, allow_unready: bool = False,
                        verify_upstream: bool = False) -> list[dict]:
    """Build/verify the complete batch before the first write.

    Production calls this inside rebuild-and-retry's isolated git transaction.
    Expected source/integrity errors during preparation may leave the candidate
    untouched; errors once writing begins always propagate, aborting publication.
    """
    repo, out = repo_root.resolve(), out_root.resolve()
    if out_root.absolute() != out:
        raise ValueError("Symlink in Derived output root")
    # Prevent any destination other than the normal Derived root or an isolated scratch root.
    if out != data_derived_dir(repo) and (out == repo or repo in out.parents or out in repo.parents):
        raise ValueError("Unexpected PlayerPerformance output root")
    if len(set(leagues)) != len(leagues):
        raise ValueError("Duplicate league request")
    try:
        plans = [prepare_league(repo, out, league, scope, availability_root=availability_root, reuse=reuse)
                 for league in leagues]
        for plan in plans:
            verify_prepared(repo, plan, availability_root)
        if verify_upstream:
            # Existing Availability remains the owner. Its independent source-only
            # reconstruction must agree with the exact accepted weekly evidence.
            years = {candidate.identity.nfl_season for plan in plans for candidate, _, _ in plan.candidates}
            with tempfile.TemporaryDirectory() as tmp:
                upstream = Path(tmp)
                restore_availability(repo, upstream, years)
                for plan in plans:
                    verify_prepared(repo, plan, upstream)
            for plan in plans:
                verify_prepared(repo, plan, availability_root)
    except (ValueError, KeyError, OSError) as exc:
        if not allow_unready or check_only:
            raise
        # No writes have occurred anywhere in this batch.
        return [{"CanonicalLeagueID": league, "Scope": scope, "CatalogueWritten": 0,
                 "Seasons": [], "CandidateDeferred": str(exc)} for league in leagues]
    results = []
    for plan in plans:
        summaries = []
        for candidate, _, build_seconds in plan.candidates:
            start = perf_counter()
            base = validate_target(out, candidate)
            differences = sum(not (base / name).is_file() or (base / name).read_bytes() != raw
                              for name, raw in candidate.files.items())
            if check_only:
                summary = {"Written": 0, "WouldWrite": differences, "Unchanged": len(candidate.files) - differences,
                           "ScoredWeeks": list(candidate.scored_weeks), "ThroughWeek": candidate.through_week}
            else:
                summary = write_candidate(out, candidate)
            summaries.append({"SettingsHash": candidate.identity.settings_hash,
                              "NFLSeason": candidate.identity.nfl_season,
                              "BuildSeconds": round(build_seconds, 3),
                              "WriteAndVerifySeconds": round(perf_counter() - start, 3), **summary})
        changed = not plan.path.is_file() or plan.path.read_bytes() != plan.raw
        if changed and not check_only:
            plan.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=plan.path.parent, delete=False) as handle:
                handle.write(plan.raw)
                temporary = Path(handle.name)
            try:
                os.replace(temporary, plan.path)
            finally:
                temporary.unlink(missing_ok=True)
        if not check_only:
            read_catalogue(out, plan.catalogue.league_id)
        results.append({"CanonicalLeagueID": plan.catalogue.league_id, "Scope": scope,
                        "CatalogueWritten": int(changed and not check_only),
                        "CatalogueWouldWrite": int(changed), "CatalogueBytes": len(plan.raw),
                        "Seasons": summaries})
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--league", required=True)
    parser.add_argument("--scope", choices=("current", "all"), required=True)
    parser.add_argument("--out-root", type=Path, required=True, help="isolated scratch directory outside repository")
    parser.add_argument("--availability-root", type=Path)
    args = parser.parse_args()
    print(json.dumps(materialize_scratch(args.repo_root, args.out_root, args.league, args.scope,
                                         availability_root=args.availability_root), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


