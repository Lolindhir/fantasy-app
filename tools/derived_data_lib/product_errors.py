"""Error types of Shared Derived products that consumer generators also need.

Kept free of any source read, so an App generator can catch a product error without importing the module that reads
canonical facts (consumer role gate, Issue #2021). The product modules re-export these names.
"""
from __future__ import annotations


class LeagueTeamsError(ValueError):
    """Incomplete or contradicting canonical member/roster evidence (fail closed)."""


class DraftReviewError(ValueError):
    """Contradicting or incomplete evidence for the draft review (fail closed)."""


class TradeReviewError(ValueError):
    """Contradicting or incomplete evidence for the trade review (fail closed)."""


class MatchupContextError(ValueError):
    """Missing or contradicting matchup input (fail closed)."""


class ScheduleArchiveError(RuntimeError):
    """Raised when a canonical schedule cannot be turned into an archive safely."""


class TeamInjuryImpactError(ValueError):
    """Unusable or contradicting inputs (fail closed)."""


class SeasonStatisticsError(ValueError):
    """Incomplete or contradicting evidence (fail closed)."""


class WeeklyRecapsError(ValueError):
    """Incomplete or contradicting evidence (fail closed)."""


class OutlookError(ValueError):
    """Inputs cannot safely produce the current-season team-cap outlook."""


class RivalryError(ValueError):
    """Incomplete or contradicting evidence (fail closed)."""


class BestTeamsError(ValueError):
    """Missing or contradicting inputs (fail closed)."""


class LifecycleError(ValueError):
    """Missing or contradicting lifecycle input (fail closed)."""


class DraftBuildError(ValueError):
    """Raised when a draft cannot be built consistently (fail closed)."""


class PlayersReadModelError(RuntimeError):
    """Inputs are missing or inconsistent (fail closed)."""


class PlayerRefsError(ValueError):
    """The league-player-refs product is missing, unreadable or does not cover a requested player and season."""


class PlayerIdBridgeError(ValueError):
    """The player-id-bridge product is missing, unreadable or malformed."""


class LeagueRostersError(ValueError):
    """Missing, foreign or contradicting league-rosters evidence (fail closed)."""


class LeaguePlayerPopulationError(ValueError):
    """Missing, foreign or contradicting league-player-population evidence (fail closed)."""


class NflRosterMembershipError(ValueError):
    """Missing, foreign or contradicting nfl-roster-membership evidence (fail closed)."""


class LeagueCoreError(ValueError):
    """Missing, foreign or contradicting league-core evidence (fail closed)."""
