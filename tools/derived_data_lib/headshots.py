"""NFL image CDN link sizing (pure string rule, no source read; moved out of players_population.py in Issue #2021)."""
from __future__ import annotations

import re

HEADSHOT_WIDTH = 160
NFL_IMAGE_URL = re.compile(r"^(?P<head>https://static\.www\.nfl\.com/image/(?:upload|private)/)(?P<transform>[^/]+)/(?P<rest>.+)$")


def sized_headshot(url: str | None, width: int = HEADSHOT_WIDTH) -> str | None:
    """Add a width transformation to an NFL image CDN link; other links and already sized links stay unchanged."""
    match = NFL_IMAGE_URL.match(url or "")
    if not match:
        return url
    transform = match["transform"]
    if any(part.startswith("w_") for part in transform.split(",")):
        return url
    return f"{match['head']}{transform},w_{width}/{match['rest']}"
