"""Error types of Shared Derived products that consumer generators also need.

Kept free of any source read, so an App generator can catch a product error without importing the module that reads
canonical facts (consumer role gate, Issue #2021). The product modules re-export these names.
"""
from __future__ import annotations


class LeagueTeamsError(ValueError):
    """Incomplete or contradicting canonical member/roster evidence (fail closed)."""


class TradeReviewError(ValueError):
    """Contradicting or incomplete evidence for the trade review (fail closed)."""
