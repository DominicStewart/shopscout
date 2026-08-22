"""Live nearby-store discovery: OpenStreetMap Overpass for branches, OSRM for travel times.

No API keys required. Falls back to the hardcoded demo stores per retailer on any failure.
"""

import math

import httpx

from app.stores import RETAILERS, STORES, TRAVEL

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
OSRM_URL = "https://router.project-osrm.org"
SEARCH_RADIUS_M = 6000
HEADERS = {"User-Agent": "shopscout/1.0 (+https://github.com/DominicStewart/shopscout)"}

_BRAND_MARKERS = {
    "tesco": ["tesco"],
    "sainsburys": ["sainsbury"],
    "asda": ["asda"],
    "morrisons": ["morrison"],
    "waitrose": ["waitrose"],
    "aldi": ["aldi"],
}

_cache: dict[tuple[float, float], list[dict]] = {}


def _haversine_km(lat1, lng1, lat2, lng2):
    rlat1, rlat2 = math.radians(lat1), math.radians(lat2)
    dlat = rlat2 - rlat1
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlng / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def _match_retailer(tags: dict) -> str | None:
    name = " ".join(
        tags.get(k, "") for k in ("name", "brand", "operator")
    ).lower()
    for retailer, markers in _BRAND_MARKERS.items():
        if any(m in name for m in markers):
            return retailer
    return None


def _overpass_nearest(lat: float, lng: float) -> dict[str, dict]:
    query = (
        f'[out:json][timeout:8];nwr["shop"~"supermarket|convenience"]'
        f"(around:{SEARCH_RADIUS_M},{lat},{lng});out center 200;"
    )
    r = None
    for url in OVERPASS_URLS:
        try:
            r = httpx.post(url, data={"data": query}, headers=HEADERS, timeout=6)
            r.raise_for_status()
            break
        except Exception:
            r = None
    if r is None:
        raise RuntimeError("all overpass mirrors failed")
    nearest: dict[str, dict] = {}
    for el in r.json().get("elements", []):
        tags = el.get("tags", {})
        retailer = _match_retailer(tags)
        if retailer is None:
            continue
        el_lat = el.get("lat") or el.get("center", {}).get("lat")
        el_lng = el.get("lon") or el.get("center", {}).get("lon")
        if el_lat is None:
            continue
        dist = _haversine_km(lat, lng, el_lat, el_lng)
        if retailer not in nearest or dist < nearest[retailer]["dist_km"]:
            nearest[retailer] = {
                "retailer": retailer,
                "name": tags.get("name", retailer.title()),
                "lat": el_lat,
                "lng": el_lng,
                "dist_km": round(dist, 2),
            }
    return nearest


def _osrm_round_trip_minutes(lat: float, lng: float, stores: list[dict]) -> list[float | None]:
    coords = ";".join([f"{lng},{lat}"] + [f"{s['lng']},{s['lat']}" for s in stores])
    r = httpx.get(
        f"{OSRM_URL}/table/v1/driving/{coords}",
        params={"sources": 0, "annotations": "duration"},
        headers=HEADERS,
        timeout=8,
    )
    r.raise_for_status()
    durations = r.json()["durations"][0][1:]
    return [round(2 * d / 60, 1) if d is not None else None for d in durations]


def nearby_stores(lat: float, lng: float) -> list[dict]:
    """Nearest branch per retailer with round-trip driving minutes.

    Live per-retailer results; any retailer that cannot be resolved live gets
    its hardcoded demo fallback so the optimizer always sees all six.
    """
    key = (round(lat, 3), round(lng, 3))
    if key in _cache:
        return _cache[key]

    live: dict[str, dict] = {}
    try:
        found = _overpass_nearest(lat, lng)
        stores = list(found.values())
        if stores:
            minutes = _osrm_round_trip_minutes(lat, lng, stores)
            for store, mins in zip(stores, minutes):
                if mins is not None:
                    live[store["retailer"]] = {
                        "retailer": store["retailer"],
                        "name": store["name"],
                        "travel_minutes": mins,
                        "source": "live",
                    }
    except Exception:
        pass

    fallback_names = {s["retailer"]: s["name"] for s in STORES}
    result = [
        live.get(r)
        or {
            "retailer": r,
            "name": fallback_names[r],
            "travel_minutes": TRAVEL[r],
            "source": "fallback",
        }
        for r in RETAILERS
    ]
    if live:  # cache only successful lookups so transient failures don't stick
        _cache[key] = result
    return result


def travel_map(lat: float | None, lng: float | None) -> dict[str, float]:
    if lat is None or lng is None:
        return TRAVEL
    return {s["retailer"]: float(s["travel_minutes"]) for s in nearby_stores(lat, lng)}
