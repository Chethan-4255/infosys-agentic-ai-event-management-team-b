"""Find where a venue is on the map from its name and address.

Uses OpenStreetMap's free Nominatim service, so no API key is needed. Its rules ask
for at most one request per second and a User-Agent that names the app, which this
module follows. It is only called when a host creates a venue or changes its name
or address, so the traffic stays tiny.

If nothing is found, or the service cannot be reached, the venue is still saved,
just without coordinates; the map then leaves it out until the address is fixed.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request

from core.config import get_settings
from observability.logger import get_logger

logger = get_logger("services.geocoding")

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "EventAI-venue-map/1.0 (Infosys Springboard student project)"
TIMEOUT_SECONDS = 8
SECONDS_BETWEEN_REQUESTS = 1.1


def _search(query: str) -> tuple[float, float] | None:
    """Ask Nominatim for one place in India matching ``query``."""
    params = urllib.parse.urlencode({"q": query, "format": "json", "limit": 1, "countrycodes": "in"})
    request = urllib.request.Request(f"{NOMINATIM_URL}?{params}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        results = json.load(response)
    if not results:
        return None
    return round(float(results[0]["lat"]), 6), round(float(results[0]["lon"]), 6)


def find_coordinates(name: str, location: str) -> tuple[float, float] | None:
    """Return the latitude and longitude of a venue, or None when it cannot be found.

    Tries the most exact search first: the venue name with its address, then the
    address alone, then only the city and state (the last two parts of the address).
    """
    if not get_settings().geocoding_enabled:
        return None
    parts = [part.strip() for part in location.split(",") if part.strip()]
    queries = [f"{name}, {location}", location]
    if len(parts) >= 2:
        queries.append(", ".join(parts[-2:]))

    tried: list[str] = []
    for query in queries:
        if query in tried:
            continue
        if tried:
            time.sleep(SECONDS_BETWEEN_REQUESTS)
        tried.append(query)
        try:
            found = _search(query)
        except Exception as exc:  # network errors, timeouts, bad replies
            logger.warning("Could not look up the map position of '%s': %s", name, exc)
            return None
        if found:
            logger.info("Map position of '%s' found from '%s'", name, query)
            return found
    logger.warning("No map position found for '%s' (%s)", name, location)
    return None
