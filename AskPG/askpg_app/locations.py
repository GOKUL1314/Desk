"""Location names and local time zones shared with the Discover picker."""

from __future__ import annotations

import json
import unicodedata

from askpg_app.config import BASE_DIR


def location_key(name: str) -> str:
    """Match accented and unaccented place names without changing display labels."""
    decomposed = unicodedata.normalize("NFD", name.strip().casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


PICKER_LOCATIONS: dict[str, str] = json.loads(
    (BASE_DIR / "static" / "cities" / "locations.json").read_text(encoding="utf-8")
)
