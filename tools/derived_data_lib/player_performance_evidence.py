"""Shared qualified weekly evidence adapter (ADR-125)."""
from .player_performance import WeekEvidence

ROSTER_OPPORTUNITY = frozenset(("ACT", "INA", "RES", "PUP"))
EXPLICIT_EXCLUDED = frozenset(("DEV", "CUT", "RET"))


def qualify_week(week, final, row, availability, schedule, snap_covered, ambiguous=False, *,
                 include_touchdown_points=False):
    """Use only the resolved player's own final REG evidence; no latest-team fallback."""
    if not final or ambiguous:
        return WeekEvidence(week, False)
    td = row.get("touchdown_points") if include_touchdown_points and row else None
    if row and row.get("zero_stat_game_id") and availability is None:
        return WeekEvidence(week, False)
    if availability is None:
        return WeekEvidence(week, True, row["points"] if row else None,
                            row["snaps"] if row and row["snaps"] > 0 else None,
                            row["kick_attempts"] if row else None, touchdown_points=td)
    participation = availability.get("Participation") or {}
    played = availability.get("Played")
    status = (availability.get("Roster") or {}).get("Status")
    no_game = participation.get("Evidence") in ("bye", "cancelled-game")
    game = schedule.get(availability.get("GameID"))
    valid_game = bool(game and game["Week"] == week and
                      availability.get("Team") in (game["HomeTeam"], game["AwayTeam"]))
    if row and row.get("zero_stat_game_id") and (not valid_game or no_game or played is not True
            or availability.get("GameID") != row["zero_stat_game_id"]):
        # Positive snap evidence contradicts the availability/schedule input.
        # Do not silently downgrade it to a no-game/known zero.
        return WeekEvidence(week, False)
    if no_game:
        if played is True or (row and any(row[k] != 0 for k in ("points", "snaps", "kick_attempts"))):
            return WeekEvidence(week, False)
        # A net-zero row can contain a TD offset by negative contributions.
        # Preserve the old no-game qualification, but do not claim a split.
        zero_td = 0.0 if include_touchdown_points and (row is None or td == 0) else None
        return WeekEvidence(week, True, 0, 0, 0, False, False, zero_td)
    opportunity = None
    if valid_game:
        if played is True or status in ROSTER_OPPORTUNITY:
            opportunity = True
        elif (played is False and status in EXPLICIT_EXCLUDED and
              availability.get("State") == "not-on-active-roster"):
            opportunity = False
    if row:
        points, snaps, attempts = (row[k] for k in ("points", "snaps", "kick_attempts"))
        # A zero-filled snap value isn't proof when snap evidence is missing.
        if not snaps and not snap_covered and played is not False:
            snaps = None
        if played is False and (points != 0 or (snaps or 0) > 0 or attempts > 0):
            return WeekEvidence(week, False)
        if played is False and td != 0:
            td = None
    elif played is False and valid_game:
        points, snaps, attempts = 0, 0, 0
        td = 0.0 if include_touchdown_points else None
    else:
        points = snaps = attempts = None
    if not valid_game:
        played = None
    return WeekEvidence(week, True, points, snaps, attempts, played, opportunity, td)
