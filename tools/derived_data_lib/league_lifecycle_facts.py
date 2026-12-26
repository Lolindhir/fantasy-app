"""Persisted league-lifecycle-facts product: constants, document, serialization and read-free reader (Issue #2021, ADR-117).

The lifecycle itself stays a pure, clock-as-input function (ADR-073). Its time-independent inputs - provider status, league settings,
the scored/last league week and the regular-season games with kickoff and finality - are persisted per league season, so that
consumers (Fantasy Management) resolve the lifecycle without reading canonical sources. Drafts come from the league-drafts product,
cap deadline, buffer and model choice from data-meta. This module reads no canonical source and no clock.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from data_roots import data_derived_dir
from derived_data_lib.product_errors import LifecycleError
from league_metadata import LeagueMetadataError, data_meta_root, load_league_metadata, model_for, season_entry

from .models.lifecycle.v1 import Facts, Game
from .models.registry import UnknownModelError, get_model

PRODUCT = "league-lifecycle-facts"
SCHEMA_VERSION = 1
UTC = timezone.utc


def product_path(repo_root: Path, league_id: str, season: int) -> Path:
    return data_derived_dir(repo_root) / PRODUCT / league_id / f"{season}.json"


def _instant(value: str | None, what: str) -> datetime | None:
    if value is None:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError as exc:
        raise LifecycleError(f"{what} is not an ISO instant: {value!r}") from exc
    if moment.tzinfo is None:
        raise LifecycleError(f"{what} has no time zone: {value!r}")
    return moment.astimezone(UTC)


def build_document(
    league_id: str, season: int, provider_status: str, settings: dict[str, Any], league_scored_week: int,
    last_league_week: int, games: list[Game], input_digests: dict[str, str],
) -> dict[str, Any]:
    return {
        "Product": PRODUCT,
        "SchemaVersion": SCHEMA_VERSION,
        "CanonicalLeagueID": league_id,
        "Season": season,
        "Inputs": dict(sorted(input_digests.items())),
        "ProviderStatus": provider_status,
        "Settings": settings,
        "LeagueScoredWeek": league_scored_week,
        "LastLeagueWeek": last_league_week,
        "Games": [
            {
                "Week": game.week,
                "Key": game.key,
                "KickoffUtc": game.kickoff_utc.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ") if game.kickoff_utc else None,
                "Final": game.final,
            }
            for game in games
        ],
    }


def serialize(document: dict[str, Any]) -> str:
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n"


def _read(path: Path, what: str) -> Any:
    if not path.is_file():
        raise LifecycleError(f"{what} missing: {path}; materialize it first")
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise LifecycleError(f"{what} unreadable: {path}: {exc}") from exc


def load_facts_from_product(repo_root: Path, league_id: str, season: int) -> tuple[Any, Facts]:
    """Same result as league_lifecycle.load_facts, from persisted products and data-meta only; missing or foreign inputs fail closed."""
    document = _read(product_path(repo_root, league_id, season), "league-lifecycle-facts product")
    if (not isinstance(document, dict) or document.get("Product") != PRODUCT or document.get("SchemaVersion") != SCHEMA_VERSION
            or document.get("CanonicalLeagueID") != league_id or str(document.get("Season")) != str(season)
            or not isinstance(document.get("Settings"), dict) or not isinstance(document.get("Games"), list)):
        raise LifecycleError(f"Unexpected league-lifecycle-facts document for {league_id}/{season}")
    try:
        metadata = load_league_metadata(league_id, data_meta_root(repo_root))
        model = get_model(model_for(metadata, season, "Lifecycle"), "lifecycle")
        entry = season_entry(metadata, season)
    except (LeagueMetadataError, UnknownModelError) as exc:
        raise LifecycleError(str(exc)) from exc
    cap_deadline = _instant(entry["CapDeadline"], "CapDeadline") if "CapDeadline" in entry else None
    drafts = _read(data_derived_dir(repo_root) / "league-drafts" / league_id / f"{season}.json", "league-drafts product")
    if drafts.get("CanonicalLeagueID") != league_id or str(drafts.get("Season")) != str(season) or not isinstance(drafts.get("Drafts"), list):
        raise LifecycleError(f"league-drafts product is not a draft list of {league_id}/{season}")
    games = [
        Game(int(g["Week"]), str(g["Key"]), _instant(g.get("KickoffUtc"), "KickoffUtc"), bool(g["Final"]))
        for g in document["Games"]
    ]
    facts = Facts(
        season=season,
        provider_status=str(document["ProviderStatus"]),
        settings=document["Settings"],
        final_scored_week=int(document["LeagueScoredWeek"]),
        last_league_week=int(document["LastLeagueWeek"]),
        drafts=drafts["Drafts"],
        games=games,
        cap_deadline=cap_deadline,
        cap_buffer_days=int(entry.get("CapDeadlineBufferDays", 0)),
    )
    return model, facts


def resolve_lifecycle_from_product(repo_root: Path, league_id: str, season: int, at_utc: datetime) -> dict[str, Any]:
    """Lifecycle of ``league_id``/``season`` at ``at_utc`` (timezone-aware) from the persisted facts; same model, same output shape."""
    if at_utc.tzinfo is None:
        raise LifecycleError("AtUtc must be timezone-aware")
    model, facts = load_facts_from_product(repo_root, league_id, season)
    try:
        result = model.resolve(facts, at_utc)
    except ValueError as exc:
        raise LifecycleError(f"Lifecycle model {model.MODEL_ID} rejected the inputs: {exc}") from exc
    return {
        "CanonicalLeagueID": league_id,
        "Season": season,
        "Model": model.MODEL_ID,
        "AtUtc": at_utc.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        **result,
    }
