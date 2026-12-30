"""Global award presentation catalogue, independent of league and result history.

Stable IDs are explicit, not generated from editable display names. Legacy names
are accepted only at the compatibility boundary. Catalogue documents are pure
deliveries: neither selection nor rendering reads a previously delivered file.
"""
from __future__ import annotations

import hashlib
import copy
import json
import re
from string import Formatter
from typing import Any

SCHEMA_VERSION = 1
_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_HEX = re.compile(r"[0-9A-F]{1,6}")
_SEASON_MODELS = ("awards-v1", "awards-v2", "awards-v3", "awards-v4", "awards-v5", "awards-v6", "awards-v7", "awards-v8")
# Aggregate season awards that exist only from this model on (ADR-112); they are selected from the weekly team awards.
AGGREGATE_MODELS = ("awards-v4", "awards-v5", "awards-v6", "awards-v7", "awards-v8")  # documentation only; code asks model_has() for the capability markers


def model_has(model_id: str, marker: str) -> bool:
    """Capability marker of a selectable awards model (e.g. NEEDS_TEAM_WEEK_WINNERS, HAS_V3_METRICS)."""
    from ..models import registry
    return bool(getattr(registry.get_model(model_id, selection=registry.SELECTABLE), marker, False))


def _weekly_recap_models() -> tuple[str, ...]:
    from ..models import registry
    return registry.weekly_recap_models()


def _weekly_player_rules(hint, metrics):
    """One rule presentation per registered weekly-recap model that computes player awards (ADR-131)."""
    from ..models import registry
    return [_rule(m, hint, metrics) for m in registry.weekly_recap_models() if registry.weekly_recap_player_awards(m)]


# Definitions counted per manager (ADR-112); the order is the fixed column order of the history rows.
MANAGER_SEASON_DEFINITIONS = ("manager-of-the-season", "coach-of-the-season", "champion", "runner-up",
                              "third-place", "regular-season-winner")
HONOR_OWNER_DEFINITIONS = ("giant-slayer", "player-of-the-season", "championship-ring")
MANAGER_WEEK_DEFINITIONS = ("best-manager", "best-coach")

# These names are immutable legacy *input aliases*, not presentation keys.
SEASON_ALIASES = (
    ("Best Performer", "best-performer"),
    ("Streaker", "streaker"),
    ("Overperformer", "overperformer"),
    ("Brick Wall", "brick-wall"),
    ("Clutch Peaker", "clutch-peaker"),
    ("Most Improved", "most-improved"),
)
# Aggregate season awards (awards-v4, ADR-112): most regular-season weeks won as Best Manager / Best Coach.
AGGREGATE_ALIASES = (
    ("Manager of the Season", "manager-of-the-season"),
    ("Coach of the Season", "coach-of-the-season"),
)
# Position awards of the managers (awards-v7, Issue #2101, ADR-128); the model maps each one to its position.
POSITION_DEFINITIONS = ("quarterback-whisperer", "backfield-architect", "receiver-specialist", "tight-end-guru")
# Season results that exist only from awards-v5 on (Issue #1919 P2, ADR-124).
V5_DEFINITIONS = ("giant-slayer", "player-of-the-season", "championship-ring")
PLAYER_ALIASES = (
    ("MVP", "week-mvp"),
    ("MatchupHero", "matchup-hero"),
    ("Heartbreaker", "heartbreaker"),
    ("UnsungHero", "unsung-hero"),
)
LEGACY_ALIASES = (
    ("ChampOfChamps", "league-legacy-all-time-leader"),
    ("RegularSeasonKing", "league-legacy-regular-season-king"),
    ("PodiumMachine", "league-legacy-podium-machine"),
    ("AwardCollector", "league-legacy-award-collector"),
)


def legacy_definition_id(family: str, key: str) -> str:
    """Translate a known legacy token, never a current display name."""
    aliases = {"season": SEASON_ALIASES, "player": PLAYER_ALIASES, "legacy": LEGACY_ALIASES}
    try:
        return dict(aliases[family])[key]
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Unknown legacy award alias: {family!r}/{key!r}") from exc


def unicode_icon(emoji: str) -> dict[str, Any]:
    icon = {"Kind": "unicode", "CodePoints": [f"{ord(char):X}" for char in emoji]}
    validate_icon(icon)
    return icon


def validate_icon(icon: dict[str, Any]) -> None:
    """The first supported kind is Unicode. Future asset kinds need explicit support."""
    if not isinstance(icon, dict) or set(icon) != {"Kind", "CodePoints"} or icon["Kind"] != "unicode":
        raise ValueError("Unsupported icon descriptor")
    points = icon["CodePoints"]
    if not isinstance(points, list) or not points:
        raise ValueError("Unicode icon must contain code points")
    for point in points:
        if not isinstance(point, str) or not _HEX.fullmatch(point):
            raise ValueError("Invalid Unicode code point")
        value = int(point, 16)
        if value > 0x10FFFF or 0xD800 <= value <= 0xDFFF or value < 0x20 or 0x7F <= value <= 0x9F:
            raise ValueError("Invalid Unicode icon scalar")


def _category(key: str, label: str, order: int, icon: str | None = None) -> dict[str, Any]:
    return {"ID": key, "Name": label, "Order": order,
            **({"Icon": unicode_icon(icon)} if icon is not None else {})}


def _rule(rule_id: str, description: str | None = None,
          metrics: tuple[str, ...] = ()) -> dict[str, Any]:
    # Metric IDs are declared here; values and units come from source evidence.
    return {"RuleID": rule_id, "Description": description,
            "MetricDefinitions": [{"ID": metric} for metric in metrics]}


def _definition(key: str, name: str, icon: str | None, category: dict[str, Any],
                order: int, *, kind: str = "award", subject: str = "team",
                period: str = "season", plural: str | None = None,
                description: str | None = None, rules: list[dict[str, Any]] | None = None,
                variants: dict[str, Any] | None = None,
                record: dict[str, str] | None = None) -> dict[str, Any]:
    return {
        "DefinitionID": key, "Kind": kind, "SubjectKind": subject, "PeriodKind": period,
        **({"Record": record} if record else {}),
        "Display": {
            "Name": name, "Plural": plural, "Description": description,
            "Icon": unicode_icon(icon) if icon is not None else None,
            "Category": dict(category), "Order": order,
            **({"Variants": variants} if variants else {}),
        },
        "RulePresentations": rules or [],
    }


def _season_rules(description: str | None = None, metrics: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    return [_rule(model, description, metrics) for model in _SEASON_MODELS]


# Presentation of the generic league records (ADR-100): (group, key, subject, icon, title, description, caption).
# The group and key address the published league-records product; the subject says who holds a record. Texts name no model rule or number,
# the published unit decides the value format. Order is the display order inside the group. Biggest Upset has its own tile layout (above).
RECORD_PRESENTATION: tuple[tuple[str, str, str, str, str, str, str | None], ...] = (
    ("League", "HighestScore", "team", "🚀", "Highest Score", "The most points a team has scored in a single matchup.", None),
    ("League", "BiggestWin", "team", "💥", "Biggest Win", "The largest winning margin in a single matchup.", None),
    ("League", "ClosestWin", "team", "🤏", "Closest Win", "The narrowest winning margin in a single matchup.", None),
    ("League", "LongestWinStreak", "team", "🔥", "Longest Win Streak", "The longest run of consecutive wins.", "wins in a row"),
    ("League", "BestRecord", "team", "📈", "Best Regular-Season Record", "The best regular-season win percentage of a team in one season.", None),
    ("League", "MostPointsPerGame", "team", "🎯", "Most Points per Game", "The highest regular-season scoring average of a team in one season.", "pts / game"),
    ("League", "MostUpsetWins", "team", "🐺", "Most Upset Wins", "The most wins as the underdog in one season, measured by the pregame win chance.", "upset wins"),
    ("Owners", "BestLineupEfficiency", "owner", "🧠", "Best Lineup Efficiency", "The share of the best possible lineup points that a manager actually started in one season.", None),
    ("Players", "HighestPlayerScore", "player", "⭐", "Highest Player Score", "The most points a single player has scored for a team in one week.", None),
    ("Players", "MostStarterPoints", "player", "🏅", "Most Starter Points in a Season", "The most points a player has scored in the starting lineup of a team in one season.", None),
)


def _kebab(key: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "-", key).lower()


def definitions() -> list[dict[str, Any]]:
    """Return fresh JSON-ready definitions, in explicit stable catalogue order."""
    regular = _category("regular-season", "Regular Season", 2, "🔥")
    special = _category("special", "Special", 1, "🎯")
    weekly_team = _category("weekly-team", "Team Awards", 1)
    weekly_player = _category("weekly-player", "Player Awards", 2)
    achievement = _category("placement", "Achievements", 1)
    legacy = _category("league-legacy", "League Legacy", 1)
    records = _category("league-record", "Records", 1)
    summaries = _category("weekly-summary", "Weekly Summary", 3)
    result = [
        _definition("best-performer", "Best Performer", "🔥", regular, 1,
                    rules=_season_rules("Highest regular-season points.", ("points", "points-per-game"))),
        _definition("streaker", "Streaker", "⚡", regular, 2,
                    rules=_season_rules("Highest win streak score.", ("longest-win-streak", "win-streak-score"))),
        _definition("overperformer", "Overperformer", "🚀", regular, 3, rules=[
            _rule("awards-v1", "Highest legacy efficiency score.", ("efficiency-score",)),
            _rule("awards-v2", "Highest mean points above pregame projection.", ("projection-delta", "projection-games")),
            _rule("awards-v3", "Highest mean points above pregame projection, adjusted by the league mean.",
                  ("projection-delta", "projection-games", "league-adjusted-projection-delta")),
            _rule("awards-v4", "Highest mean points above pregame projection, adjusted by the league mean.",
                  ("projection-delta", "projection-games", "league-adjusted-projection-delta")),
            _rule("awards-v5", "Highest mean points above pregame projection, adjusted by the league mean.",
                  ("projection-delta", "projection-games", "league-adjusted-projection-delta")),
            _rule("awards-v6", "Highest mean points above pregame projection, adjusted by the league mean.",
                  ("projection-delta", "projection-games", "league-adjusted-projection-delta")),
            _rule("awards-v7", "Highest mean points above pregame projection, adjusted by the league mean.",
                  ("projection-delta", "projection-games", "league-adjusted-projection-delta")),
        ]),
        _definition("brick-wall", "Brick Wall", "🧱", regular, 4, rules=[
            _rule("awards-v1", "Highest legacy Iron Will score.", ("iron-will-score",)),
            _rule("awards-v2", "Most wins against opponents scoring above their own season average.",
                  ("above-average-opponent-wins", "above-average-opponents")),
            _rule("awards-v3", "Most wins against opponents scoring above their own season average; includes surplus withstood.",
                  ("above-average-opponent-wins", "above-average-opponents", "opponent-surplus-withstood")),
            _rule("awards-v4", "Most wins against opponents scoring above their own season average; includes surplus withstood.",
                  ("above-average-opponent-wins", "above-average-opponents", "opponent-surplus-withstood")),
            _rule("awards-v5", "Most wins against opponents scoring above their own season average; includes surplus withstood.",
                  ("above-average-opponent-wins", "above-average-opponents", "opponent-surplus-withstood")),
            _rule("awards-v6", "Most wins against opponents scoring above their own season average; includes surplus withstood.",
                  ("above-average-opponent-wins", "above-average-opponents", "opponent-surplus-withstood")),
            _rule("awards-v7", "Most wins against opponents scoring above their own season average; includes surplus withstood.",
                  ("above-average-opponent-wins", "above-average-opponents", "opponent-surplus-withstood")),
        ]),
        _definition("clutch-peaker", "Clutch Peaker", "🎯", special, 5,
                    rules=_season_rules("Highest improvement from regular-season to playoff placement, including the playoff-place adjustment.",
                                        ("regular-place", "playoff-place", "clutch-peaker-score"))),
        _definition("most-improved", "Most Improved", "💪", regular, 6,
                    rules=_season_rules("Highest improvement score compared with the previous season.", ("improvement-score",))),
        _definition("manager-of-the-season", "Manager of the Season", "🏅", regular, 7,
                    description="Most regular-season weeks won as Best Manager; ties by season potential points.",
                    rules=[_rule("awards-v4", "Most regular-season weeks won as Best Manager; ties by season potential points.",
                                 ("weeks-won", "weeks-counted", "potential-points")),
                           _rule("awards-v5", "Most regular-season weeks won as Best Manager; ties by season potential points.",
                                 ("weeks-won", "weeks-counted", "potential-points")),
                           _rule("awards-v6", "Most regular-season weeks won as Best Manager; ties by season potential points, then the better regular-season place.",
                                 ("weeks-won", "weeks-counted", "potential-points")),
                           _rule("awards-v7", "Most regular-season weeks won as Best Manager; ties by season potential points, then the better regular-season place.",
                                 ("weeks-won", "weeks-counted", "potential-points"))],
                    variants={"hall-of-fame": {"Name": "Season Manager"}}),
        _definition("coach-of-the-season", "Coach of the Season", "🎯", regular, 8,
                    description="Most regular-season weeks won as Best Coach; ties by season efficiency.",
                    rules=[_rule("awards-v4", "Most regular-season weeks won as Best Coach; ties by season efficiency.",
                                 ("weeks-won", "weeks-counted", "efficiency-percent", "actual-starter-points", "potential-points")),
                           _rule("awards-v5", "Most regular-season weeks won as Best Coach; ties by season efficiency.",
                                 ("weeks-won", "weeks-counted", "efficiency-percent", "actual-starter-points", "potential-points")),
                           _rule("awards-v6", "Most regular-season weeks won as Best Coach; ties by season efficiency, then the better regular-season place.",
                                 ("weeks-won", "weeks-counted", "efficiency-percent", "actual-starter-points", "potential-points")),
                           _rule("awards-v7", "Most regular-season weeks won as Best Coach; ties by season efficiency, then the better regular-season place.",
                                 ("weeks-won", "weeks-counted", "efficiency-percent", "actual-starter-points", "potential-points"))],
                    variants={"hall-of-fame": {"Name": "Season Coach"}}),
        _definition("giant-slayer", "Giant Slayer", "🗡️", regular, 9,
                    description="Most regular-season wins as the underdog; ties by upset wins.",
                    rules=[_rule("awards-v5", "Most regular-season wins with a pregame win chance below the underdog threshold; ties by upset wins.",
                                 ("underdog-wins", "upset-wins", "known-chance-games")),
                    _rule("awards-v6", "Most regular-season wins with a pregame win chance below the underdog threshold; ties by upset wins, then the lowest mean underdog win chance, then the better regular-season place.",
                                 ("underdog-wins", "upset-wins", "known-chance-games")),
                        _rule("awards-v7", "Most regular-season wins with a pregame win chance below the underdog threshold; ties by upset wins, then the lowest mean underdog win chance, then the better regular-season place.",
                                 ("underdog-wins", "upset-wins", "known-chance-games"))]),
        _definition("player-of-the-season", "Player of the Season", "⭐", regular, 10, subject="player", plural="Players of the Season",
                    description="Most regular-season Week MVP awards; ties by regular-season starter points.",
                    rules=[_rule("awards-v5", "Most regular-season Week MVP awards; ties by regular-season starter points.",
                                 ("week-mvps", "starter-points")),
                    _rule("awards-v6", "Most regular-season Week MVP awards; ties by regular-season starter points, then the lowest player ID.",
                                 ("week-mvps", "starter-points")),
                        _rule("awards-v7", "Most regular-season Week MVP awards; ties by regular-season starter points, then the lowest player ID.",
                                 ("week-mvps", "starter-points"))]),
        *(_definition(key, name, icon, regular, order,
                      description=f"Most regular-season weeks with the best {label} contribution to the best possible lineup; ties by season points of the position.",
                      rules=[_rule("awards-v7", f"Most regular-season weeks with the best {label} contribution to the best possible lineup, flex spots included; ties by season points of the position, then the better regular-season place.",
                                   ("weeks-won", "weeks-counted", "position-points"))])
          for order, (key, name, icon, label) in enumerate((
              ("quarterback-whisperer", "Quarterback Whisperer", "🏈", "quarterback"),
              ("backfield-architect", "Backfield Architect", "🏗️", "running back"),
              ("receiver-specialist", "Receiver Specialist", "🧤", "wide receiver"),
              ("tight-end-guru", "Tight End Guru", "🧘", "tight end")), 11)),
        _definition("championship-ring", "Championship Ring", "💍", achievement, 5, subject="player", plural="Championship Rings",
                    description="Every player on the champion's roster in any leg of the final series; starters are marked.",
                    rules=[_rule("awards-v5", "Union of the champion roster over all legs of the final series; role starter when started in at least one leg.",
                                 ("weeks-started", "weeks-rostered", "series-total-points", "series-starter-points",
                                  "season-total-points", "season-starter-points")),
                    _rule("awards-v6", "Union of the champion roster over all legs of the final series; role starter when started in at least one leg.",
                                 ("weeks-started", "weeks-rostered", "series-total-points", "series-starter-points",
                                  "season-total-points", "season-starter-points")),
                        _rule("awards-v7", "Union of the champion roster over all legs of the final series; role starter when started in at least one leg.",
                                 ("weeks-started", "weeks-rostered", "series-total-points", "series-starter-points",
                                  "season-total-points", "season-starter-points"))]),
        _definition("best-manager", "Best Manager", "🏅", weekly_team, 1, period="week",
                    description="Highest legal best-ball potential points.",
                    variants={"recap": {"Templates": {"Value": "{PotentialPoints}", "Unit": " pts"}},
                              "hall-of-fame": {"Name": "Weekly Manager"}}),
        _definition("best-coach", "Best Coach", "🎯", weekly_team, 2, period="week",
                    description="Highest actual lineup efficiency.",
                    variants={"recap": {"Templates": {"Value": "{EfficiencyPercent}%",
                                                     "Detail": "{ActualStarterPoints} / {PotentialPoints} possible pts"}},
                              "hall-of-fame": {"Name": "Weekly Coach"}}),
    ]
    for order, (key, label, plural, icon, hint, metrics) in enumerate((
        ("week-mvp", "Week MVP", "Week MVPs", "🏆", "Highest-scoring player of the week", ("points",)),
        ("matchup-hero", "Matchup Hero", "Matchup Heroes", "⚡", "Decided a win that would otherwise have been lost", ("points", "swing", "margin")),
        ("heartbreaker", "Heartbreaker", "Heartbreakers", "💔", "Big week, but the team still lost", ("points", "margin")),
        ("unsung-hero", "Unsung Hero", "Unsung Heroes", "🪑", "Bench player who would have flipped a lost matchup", ("points", "gain", "margin")),
    ), 1):
        result.append(_definition(key, label, icon, weekly_player, order, subject="player", period="week",
                                  plural=plural, rules=_weekly_player_rules(hint, metrics),
                                  variants={"leaderboard": {"Name": f"Most {plural}"}}))
    for order, (key, label, icon) in enumerate((
        ("champion", "Champion", "🏆"),
        ("runner-up", "Runner-up", "🥈"),
        ("third-place", "Third Place", "🥉"),
        ("regular-season-winner", "Regular Season Winner", "👑"),
    ), 1):
        result.append(_definition(key, label, icon, achievement, order, kind="achievement"))
    for order, (key, label, icon, hint, variants) in enumerate((
        ("league-legacy-all-time-leader", "Champ of Champs", "🏆", "Best all-time overall placement", {"leaderboard": {"Name": "All-Time Leader"}}),
        ("league-legacy-regular-season-king", "Regular Season King", "👑", "Best all-time regular-season table", None),
        ("league-legacy-podium-machine", "Podium Machine", "🥇", "Most top-3 playoff finishes", None),
        ("league-legacy-award-collector", "Award Collector", "🎖️", "Most historical season awards", None),
    ), 1):
        result.append(_definition(key, label, icon, legacy, order, kind="leaderboard", period="all-time",
                                  description=hint, variants=variants))
    result.extend([
        _definition("award-legend", "Award Legend", None, legacy, 5, kind="summary", subject="league", period="all-time"),
        _definition("manager-award-history", "Manager Awards", None, legacy, 6, kind="leaderboard", subject="team", period="all-time",
                    description="Season awards and placements counted per manager (ADR-112)."),
        _definition("season-honor-history", "Manager Season Honors", None, legacy, 7, kind="leaderboard", subject="team", period="all-time",
                    description="Giant Slayer, Player of the Season and Championship Ring seasons counted per manager."),
        _definition("position-award-history", "Manager Position Awards", None, legacy, 8, kind="leaderboard", subject="team", period="all-time",
                    description="Position awards counted per manager."),
        _definition("player-honor-history", "Player Season Honors", None, weekly_player, 6, kind="leaderboard", subject="player",
                    period="all-time", description="Player of the Season awards and Championship Rings counted per player."),
        _definition("manager-week-award-history", "Manager Weekly Awards", None, weekly_team, 5, kind="leaderboard", subject="team",
                    period="all-time", description="Best Manager and Best Coach weeks counted per manager."),
        _definition("player-award-history", "Player Awards", None, weekly_player, 5, kind="leaderboard", subject="player", period="all-time"),
        _definition("biggest-upset", "Biggest Upset", "💥", records, 1, kind="record", subject="matchup", period="all-time",
                    rules=[_rule("league-records-v1", "Lowest recorded pregame win chance of a regular-season upset winner.",
                                 ("winner-pregame-win-probability", "winner-points", "loser-points"))]),
        *[_definition(f"record-{_kebab(key)}", title, icon, records, order, kind="record", subject=subject, period="all-time",
                      description=description, rules=[_rule("league-records-v2", description)],
                      record={"Group": group, "Key": key, **({"Caption": caption} if caption else {})})
          for order, (group, key, subject, icon, title, description, caption) in enumerate(RECORD_PRESENTATION, 2)],
        _definition("biggest-underdog-win", "Biggest Underdog Win", None, summaries, 1, kind="summary", subject="matchup", period="week"),
        _definition("all-favorites-won", "All Favorites Won", None, summaries, 2, kind="summary", subject="league", period="week"),
    ])
    # Fixed reducer metadata and data-owned result templates.
    by_id = {item["DefinitionID"]: item for item in result}
    # awards-v8 keeps every selection of awards-v7 (ADR-129): the explicitly listed v7 presentations apply unchanged.
    for item in result:
        ids = [rule["RuleID"] for rule in item["RulePresentations"]]
        if "awards-v7" in ids and "awards-v8" not in ids:
            item["RulePresentations"].append({**copy.deepcopy(item["RulePresentations"][ids.index("awards-v7")]), "RuleID": "awards-v8"})
    legacy_templates = {
        "league-legacy-all-time-leader": {"Value": "#1 Overall", "LeaderboardValue": "#1 Overall standings"},
        "league-legacy-regular-season-king": {"Value": "#1 Regular Season", "LeaderboardValue": "#1 Regular season standings"},
        "league-legacy-podium-machine": {"ValueSingular": "{Count} Podium", "ValuePlural": "{Count} Podiums",
                                          "LeaderboardValueSingular": "{Count} Playoff podium", "LeaderboardValuePlural": "{Count} Playoff podiums"},
        "league-legacy-award-collector": {"ValueSingular": "{Count} Award", "ValuePlural": "{Count} Awards",
                                          "LeaderboardValueSingular": "{Count} Season award", "LeaderboardValuePlural": "{Count} Season awards"},
    }
    for key, templates in legacy_templates.items():
        by_id[key]["RulePresentations"] = [{**_rule("league-legacy-v1", by_id[key]["Display"]["Description"]),
                                            "Templates": templates}]
    by_id["award-legend"]["RulePresentations"] = [_rule("award-legend-v1")]
    by_id["player-award-history"]["RulePresentations"] = [_rule("player-award-history-v1")]
    for key in ("manager-award-history", "manager-week-award-history", "season-honor-history", "position-award-history"):
        by_id[key]["RulePresentations"] = [_rule("manager-history-v1")]
    by_id["player-honor-history"]["RulePresentations"] = [_rule("player-honor-history-v1")]
    for alias, key in PLAYER_ALIASES:
        # A delivery-only bridge for archived v2 App keys. Selection and
        # historical result identities continue to use stable definition IDs.
        by_id[key]["LegacyPlayerAlias"] = alias
        by_id[key]["RulePresentations"].append({
            **_rule("player-award-history-v1"),
            "Templates": {"LeaderReason": "{Description}. {LeaderNames} {HoldVerb} the record with {Count}."},
        })
    # Presentation text of the weekly summaries; the recap view fills the fields.
    underdog_templates = {
        "Beat": "beat",
        "UpsetTag": "Upset",
        "Chance": "{Chance} %",
        "FavoriteFallback": "the favorite",
        "Aria": "{Name}: {Winner} beat {Loser}",
        "AriaUpset": "{Name} (upset): {Winner} beat {Loser}",
        "AriaChanceSuffix": " with a {Chance} percent pregame chance",
    }
    by_id["biggest-underdog-win"]["RulePresentations"] = [
        {**_rule("weekly-underdog-summary-v1"), "Templates": underdog_templates}]
    by_id["all-favorites-won"]["RulePresentations"] = [_rule("weekly-underdog-summary-v1")]
    by_id["biggest-upset"]["RulePresentations"][0]["Templates"] = {
        "Value": "{ChanceWholePercent}% win chance",
        "Reason": "{Season} Week {Week}: {WinnerTeam} beat {LoserTeam} {WinnerPoints}-{LoserPoints} with a {ChancePercent}% pregame win chance.",
        "SeasonChance": "{ChanceWholePercent}% pregame win chance",
    }
    # league-records-v2 keeps the Biggest Upset selection of v1 (ADR-100): the same presentation applies, otherwise the tile is omitted.
    upset_rules = by_id["biggest-upset"]["RulePresentations"]
    if "league-records-v2" not in [rule["RuleID"] for rule in upset_rules]:
        upset_rules.append({**copy.deepcopy(upset_rules[0]), "RuleID": "league-records-v2"})
    return result


def semantic_digest(value: Any) -> str:
    """Hash a caller's explicit projection, not a whole unrelated source document."""
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def validate_definitions(items: list[dict[str, Any]]) -> None:
    seen: set[str] = set()
    player_aliases: dict[str, str] = {}
    record_refs: set[tuple[str, str]] = set()
    categories: dict[str, dict] = {}
    for item in items:
        key = item["DefinitionID"]
        if not isinstance(key, str) or not _ID.fullmatch(key) or key in seen:
            raise ValueError(f"Invalid or duplicate definition ID: {key!r}")
        seen.add(key)
        if "LegacyPlayerAlias" in item:
            alias = item["LegacyPlayerAlias"]
            if (not isinstance(alias, str) or not alias or alias in player_aliases
                    or (item["Kind"], item["SubjectKind"], item["PeriodKind"]) != ("award", "player", "week")):
                raise ValueError(f"Invalid or duplicate legacy player alias: {alias!r}")
            player_aliases[alias] = key
        if "Record" in item:
            from ..league_records_v2 import RECORD_SPEC
            ref = item["Record"]
            pair = (ref.get("Group"), ref.get("Key")) if isinstance(ref, dict) else None
            if (item["Kind"] != "record" or pair is None or pair[1] not in RECORD_SPEC.get(pair[0], {}) or pair in record_refs
                    or not set(ref) <= {"Group", "Key", "Caption"}
                    or item["SubjectKind"] not in ("team", "owner", "player")):
                raise ValueError(f"Invalid or duplicate record reference: {key}")
            record_refs.add(pair)
        display = item["Display"]
        category = display["Category"]
        if category.get("Icon") is not None:
            validate_icon(category["Icon"])
        if categories.setdefault(category["ID"], category) != category:
            raise ValueError(f"Contradictory display category: {category['ID']}")
        if display["Icon"] is not None:
            validate_icon(display["Icon"])
        if not isinstance(display["Name"], str) or not display["Name"].strip():
            raise ValueError(f"Missing display name: {key}")
        rule_ids = [rule["RuleID"] for rule in item["RulePresentations"]]
        if len(set(rule_ids)) != len(rule_ids):
            raise ValueError(f"Duplicate rule presentation: {key}")
    if player_aliases != dict(PLAYER_ALIASES) or set(player_aliases) & seen:
        raise ValueError("Catalogue legacy player aliases contradict the compatibility contract")


def build_catalog() -> dict[str, Any]:
    """The two future delivery copies use this exact pure function."""
    items = definitions()
    validate_definitions(items)
    return {"SchemaVersion": SCHEMA_VERSION, "Product": "season-awards", "Partition": "catalog",
            "CatalogRevision": semantic_digest(items), "Definitions": items}


def render_text(definition_id: str, rule_id: str, template_id: str, values: dict[str, Any]) -> str:
    """Format a code-owned plain-text template; no attribute/index evaluation."""
    item = next((item for item in definitions() if item["DefinitionID"] == definition_id), None)
    if item is None:
        raise ValueError(f"Unknown definition {definition_id!r}")
    rule = next((rule for rule in item["RulePresentations"] if rule["RuleID"] == rule_id), None)
    if rule is None or template_id not in rule.get("Templates", {}):
        raise ValueError("Unknown rule presentation template")
    return format_text(rule["Templates"][template_id], values)


def render_variant_text(definition_id: str, variant: str, template_id: str, values: dict[str, Any]) -> str:
    """Format presentation-only templates, without inventing a rule for a source projection."""
    item = next((item for item in definitions() if item["DefinitionID"] == definition_id), None)
    if item is None:
        raise ValueError(f"Unknown definition {definition_id!r}")
    templates = item["Display"].get("Variants", {}).get(variant, {}).get("Templates", {})
    if template_id not in templates:
        raise ValueError("Unknown display variant template")
    return format_text(templates[template_id], values)


def format_text(template: str, values: dict[str, Any]) -> str:
    """Shared safe scalar substitution for both rule and display-variant templates."""
    parts = []
    for literal, field, spec, conversion in Formatter().parse(template):
        parts.append(literal)
        if field is not None:
            if not field.isidentifier() or spec or conversion or field not in values:
                raise ValueError(f"Unsupported or missing template field {field!r}")
            value = values[field]
            if type(value) not in (str, int, float):
                raise ValueError("Template values must be display scalars")
            parts.append(str(value))
    return "".join(parts)
