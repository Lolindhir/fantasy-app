"""Team name and abbreviation rule (single implementation, no source read; Issue #774, moved out of league_teams.py in Issue #2021)."""
from __future__ import annotations

NAME_SOURCE_PROVIDER = "provider"
NAME_SOURCE_OWNER_FALLBACK = "owner-fallback"
STOP_WORDS = {"team", "the"}


def team_name(provider_team_name: str | None, owner: str | None) -> tuple[str | None, str | None]:
    """Display name of a fantasy team and where it comes from: the provider team name, else ``Team <Owner>``, else unknown."""
    if provider_team_name and provider_team_name.strip():
        return provider_team_name.strip(), NAME_SOURCE_PROVIDER
    if owner and owner.strip():
        return f"Team {owner.strip()}", NAME_SOURCE_OWNER_FALLBACK
    return None, None


def _normalize(name: str) -> str:
    text = name.strip()
    # (\p{Lu}+)(\p{Lu}\p{Ll}) -> "$1 $2": a run of capitals followed by a lowercase letter splits before the last capital.
    out: list[str] = []
    for index, char in enumerate(text):
        if index >= 1 and index + 1 < len(text) and char.isupper() and text[index - 1].isupper() and text[index + 1].islower():
            out.append(" ")
        out.append(char)
    text = "".join(out)
    # ([\p{Ll}\p{N}])(\p{Lu}) -> "$1 $2"
    out = []
    for index, char in enumerate(text):
        if index >= 1 and char.isupper() and (text[index - 1].islower() or text[index - 1].isnumeric()):
            out.append(" ")
        out.append(char)
    text = "".join(out)
    # [^\p{L}\p{N}]+ -> " "
    return "".join(char if char.isalpha() or char.isnumeric() else " " for char in text).strip()


def team_abbreviation(name: str | None, team_id: int | str | None) -> str:
    """Abbreviation of a team name (one word: 3 letters, two words: 2 letters + initial, more: up to three initials); T<ID> or TBD without a name."""
    try:
        fallback = f"T{int(str(team_id)):02d}"
    except (TypeError, ValueError):
        fallback = "TBD"
    if not name or not name.strip():
        return fallback
    parts = [part for part in _normalize(name).split() if part and part.lower() not in STOP_WORDS]
    if not parts:
        return fallback
    if len(parts) == 1:
        head = parts[0][:3]
        return head[0].upper() + head[1:].lower()
    if len(parts) == 2:
        prefix = parts[0][:2]
        return prefix[0].upper() + prefix[1:].lower() + parts[1][0].upper()
    return "".join(part[0].upper() for part in parts[:3])
