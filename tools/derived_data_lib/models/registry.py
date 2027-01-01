"""Model registry: model ID -> implementation module (ADR-055).

An unknown ID, or an ID of the wrong kind, is an error; there is no default model and no fallback.
"""
from __future__ import annotations

from types import ModuleType

from .auto_cut import v1 as auto_cut_v1
from .awards import v1 as awards_v1
from .awards import v2 as awards_v2
from .awards import v3 as awards_v3
from .awards import v4 as awards_v4
from .awards import v5 as awards_v5
from .awards import v6 as awards_v6
from .awards import v7 as awards_v7
from .awards import v8 as awards_v8
from .fixed_awards import legacy_v1, legend_v1, manager_history_v1, player_history_v1, player_honor_history_v1, records_v1, underdog_v1
from .grading import v1 as grading_v1
from .league_records import v2 as league_records_v2
from .injury_impact import v1 as injury_impact_v1
from .player_contribution import v1 as player_contribution_v1
from .best_team import v1 as best_team_v1
from .best_team import v2 as best_team_v2
from .best_team import v3 as best_team_v3
from .league_formats import v1 as league_formats_v1
from .lifecycle import v1 as lifecycle_v1
from .lifecycle import v2 as lifecycle_v2
from .playoff_replay import v1 as playoff_replay_v1
from .playoff_odds import v1 as playoff_odds_v1, v2 as playoff_odds_v2
from .playoff_odds import v3 as playoff_odds_v3, v4 as playoff_odds_v4
from .repairability import v1 as repairability_v1
from .rivalry import v1 as rivalry_v1
from .rivalry import v2 as rivalry_v2
from .rivalry import v3 as rivalry_v3
from .roster_cap import v1 as roster_cap_v1
from .salary import v1 as salary_v1
from .salary_cap import v1 as salary_cap_v1
from .season_stats import v1 as season_stats_v1
from .schedule_outlook import v1 as schedule_outlook_v1
from .schedule_outlook import v2 as schedule_outlook_v2
from .schedule_outlook import v3 as schedule_outlook_v3
from .standings import v1 as standings_v1
from .team_range import v1 as team_range_v1
from .team_range import v2 as team_range_v2
from .trade_review import v1 as trade_review_v1
from .draft_review import v1 as draft_review_v1, v2 as draft_review_v2, v3 as draft_review_v3
from .weekly_recap import v1 as weekly_recap_v1
from .weekly_recap import v2 as weekly_recap_v2
from .weekly_recap import v3 as weekly_recap_v3
from .weekly_recap import v4 as weekly_recap_v4
from .win_prob import v1 as win_prob_v1
from .win_prob import v2 as win_prob_v2

SELECTABLE = "selectable"
FIXED = "fixed"
# Registered and resolvable by ID, but not yet choosable in data-meta (pre-publication products; they move to SELECTABLE together with their data-meta key).
PREPUBLICATION = "pre-publication"

_SELECTABLE_MODULES: tuple[ModuleType, ...] = (salary_v1, salary_cap_v1, roster_cap_v1, auto_cut_v1, grading_v1, standings_v1, awards_v1, awards_v2, awards_v3, awards_v4, awards_v5, awards_v6, awards_v7, awards_v8, lifecycle_v1, lifecycle_v2, repairability_v1, team_range_v1, team_range_v2, win_prob_v1, win_prob_v2, season_stats_v1, schedule_outlook_v1, schedule_outlook_v2, schedule_outlook_v3, playoff_odds_v1, playoff_odds_v2, playoff_odds_v3, playoff_odds_v4, rivalry_v1, rivalry_v2, rivalry_v3, weekly_recap_v1, weekly_recap_v2, weekly_recap_v3, weekly_recap_v4, injury_impact_v1, trade_review_v1, league_formats_v1, playoff_replay_v1, player_contribution_v1, best_team_v1, best_team_v2, best_team_v3, draft_review_v1, draft_review_v2, draft_review_v3, league_records_v2)
_FIXED_MODULES = (legacy_v1, legend_v1, manager_history_v1, player_history_v1, player_honor_history_v1, records_v1, underdog_v1)
_PREPUBLICATION_MODULES: tuple[ModuleType, ...] = ()
_MODULES = _SELECTABLE_MODULES + _FIXED_MODULES + _PREPUBLICATION_MODULES
_REGISTRY: dict[str, ModuleType] = {module.MODEL_ID: module for module in _MODULES}
if len(_REGISTRY) != len(_MODULES):
    raise RuntimeError("Duplicate model IDs in derivation registry")
_SELECTION = {module.MODEL_ID: selection for selection, modules in
              ((SELECTABLE, _SELECTABLE_MODULES), (FIXED, _FIXED_MODULES), (PREPUBLICATION, _PREPUBLICATION_MODULES)) for module in modules}

KINDS = ("auto-cut", "awards", "best-team", "draft-review", "grading", "injury-impact", "league-formats", "lifecycle", "playoff-odds", "player-contribution", "playoff-replay", "repairability", "rivalry", "roster-cap", "salary", "salary-cap", "schedule-outlook", "season-stats", "standings", "team-range", "trade-review", "weekly-recap", "win-prob") + tuple(module.KIND for module in _FIXED_MODULES)


class UnknownModelError(ValueError):
    """Raised for an unregistered model ID or an ID that belongs to another kind."""


def model_ids(*, selection: str | None = None) -> list[str]:
    """All IDs by default; metadata validation must use SELECTABLE only."""
    if selection not in (None, SELECTABLE, FIXED, PREPUBLICATION):
        raise ValueError(f"Unknown model selection class {selection!r}")
    return sorted(mid for mid in _REGISTRY if selection is None or _SELECTION[mid] == selection)


def model_selection(model_id: str) -> str:
    get_model(model_id)
    return _SELECTION[model_id]


def get_model(model_id: str, kind: str | None = None, *, selection: str | None = None) -> ModuleType:
    """Return the implementation module of ``model_id``; ``kind`` additionally checks the model kind."""
    module = _REGISTRY.get(model_id) if isinstance(model_id, str) else None
    if module is None:
        raise UnknownModelError(f"Unknown model ID {model_id!r}; registered: {', '.join(model_ids())}")
    if kind is not None and module.KIND != kind:
        raise UnknownModelError(f"Model {model_id!r} is a {module.KIND!r} model, not {kind!r}")
    if selection is not None and _SELECTION[model_id] != selection:
        raise UnknownModelError(f"Model {model_id!r} is not {selection!r}")
    return module


def weekly_recap_player_awards(model_id: str) -> bool:
    """True when the weekly-recap model ``model_id`` computes the weekly player awards (model property PLAYER_AWARDS)."""
    return bool(get_model(model_id, "weekly-recap").PLAYER_AWARDS)


def weekly_recap_models() -> tuple[str, ...]:
    """Every registered weekly-recap model ID, oldest first."""
    return tuple(m for m in model_ids() if _REGISTRY[m].KIND == "weekly-recap")


def describe(model_id: str) -> dict[str, object]:
    """ID, kind, PARAMS and docstring of a model, for snapshot provenance and reports."""
    module = get_model(model_id)
    return {"ModelId": module.MODEL_ID, "Kind": module.KIND, "Params": dict(module.PARAMS), "Description": module.__doc__, "Selection": model_selection(model_id)}
