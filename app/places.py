"""Looks up a place name and returns its coordinates and timezone.

Uses the free Open-Meteo geocoding service, which needs no key. Only the
place name the user typed is sent to it.
"""

import json
import urllib.error
import urllib.parse
import urllib.request

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


class PlaceLookupFailed(Exception):
    pass


def fetch_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=10) as response:
        return json.load(response)


def search_places(query: str, limit: int = 5) -> list[dict]:
    params = urllib.parse.urlencode(
        {"name": query, "count": limit, "language": "en", "format": "json"}
    )
    try:
        data = fetch_json(f"{GEOCODING_URL}?{params}")
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise PlaceLookupFailed("Could not reach the place search service.") from error

    places = []
    for result in data.get("results", []):
        # A place without a timezone cannot be used to convert the birth time.
        if not result.get("timezone"):
            continue
        places.append(
            {
                "name": result["name"],
                "region": result.get("admin1"),
                "country": result.get("country"),
                "latitude": result["latitude"],
                "longitude": result["longitude"],
                "timezone": result["timezone"],
            }
        )
    return places
