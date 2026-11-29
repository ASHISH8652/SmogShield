"""Air quality lookup (Open-Meteo, no API key) with a small TTL cache."""
import time
import requests

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
AQ_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
CACHE_TTL = 900  # seconds; AQI changes slowly, so 15 min keeps API calls low
_cache = {}

# (upper bound, label, colour) on the US AQI scale
BANDS = [
    (50, "Good", "#2E7D32"),
    (100, "Moderate", "#B8860B"),
    (150, "Unhealthy for sensitive groups", "#E65100"),
    (200, "Unhealthy", "#C62828"),
    (300, "Very unhealthy", "#6A1B9A"),
    (10**6, "Hazardous", "#4E0D1F"),
]


class AirQualityError(Exception):
    """Raised when a city cannot be found or the data source is unavailable."""


def categorize(aqi):
    """Return (band_index, label, colour) for a US AQI value."""
    if aqi is None or aqi < 0:
        raise ValueError("AQI must be a non-negative number")
    for i, (upper, label, colour) in enumerate(BANDS):
        if aqi <= upper:
            return i, label, colour
    raise ValueError("unreachable")


def fetch_air_quality(city):
    key = city.strip().lower()
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    try:
        g = requests.get(GEO_URL, params={"name": city, "count": 1, "language": "en"}, timeout=8)
        g.raise_for_status()
        results = g.json().get("results") or []
        if not results:
            raise AirQualityError("We couldn't find that place. Try a nearby city name.")
        place = results[0]
        a = requests.get(
            AQ_URL,
            params={"latitude": place["latitude"], "longitude": place["longitude"],
                    "current": "us_aqi,pm2_5,pm10"},
            timeout=8,
        )
        a.raise_for_status()
        cur = a.json().get("current") or {}
    except requests.RequestException as exc:
        raise AirQualityError("Air quality data is unavailable right now. Please try again.") from exc
    if cur.get("us_aqi") is None:
        raise AirQualityError("No air quality reading exists for that place yet.")
    idx, label, colour = categorize(cur["us_aqi"])
    data = {
        "place": ", ".join(p for p in (place.get("name"), place.get("admin1"), place.get("country")) if p),
        "aqi": round(cur["us_aqi"]), "pm25": cur.get("pm2_5"), "pm10": cur.get("pm10"),
        "band": idx, "label": label, "colour": colour,
    }
    _cache[key] = (time.time(), data)
    return data
