"""Choose the hotel and shortlist the places the scheduler may use."""
from statistics import fmean

from ..clients.base import PlacesClient, haversine_km
from ..models import POI, Hotel, Trip
from ..scheduler.base import Place, minutes
from .budget import rooms_needed


def nearness(km: float) -> float:
    return 1 / (1 + km / 5)


def matching(pois: list[POI], interests: list[str]) -> list[POI]:
    return [p for p in pois if p.category in interests]


def refused(trip: Trip) -> set[str]:
    """Types of place that someone in the group asked to avoid. One person's no counts for everyone."""
    return set(trip.avoid_categories or []) | {c for t in trip.travellers or [] for c in t["avoid"]}


def allowed(pois: list[POI], trip: Trip) -> list[POI]:
    no, places = refused(trip), set(trip.avoid_poi_ids or [])
    return [p for p in pois if p.category not in no and p.id not in places]


def take_turns(places: list[Place], likes: list[set[str]]) -> list[Place]:
    """Each traveller in turn gets the best place left that they like, so that nobody's interests miss the shortlist."""
    out, left = [], list(places)
    while left:
        before = len(left)
        for mine in likes:
            pick = next((p for p in left if p.category in mine), None)
            if pick:
                out.append(pick)
                left.remove(pick)
        if len(left) == before:
            break
    return out + left


def pick_hotel(hotels: list[Hotel], tier: str, group: int, nights: int, affordable: float,
               hub: tuple[float, float], pois: list[POI]) -> tuple[Hotel, int] | None:
    """Best located hotel in the tier that the budget allows. If none is affordable, the cheapest in the tier."""
    pool = [h for h in hotels if tier in ("any", h.tier)] or hotels
    if not pool:
        return None

    def price(h):
        return h.price_per_night * rooms_needed(group, h.room_capacity) * nights
    centre = (fmean(p.lat for p in pois), fmean(p.lng for p in pois)) if pois else hub
    within = [h for h in pool if price(h) <= affordable]
    if within:
        def value(h):
            spot = (h.lat, h.lng)
            return (0.4 * nearness(haversine_km(spot, hub)) + 0.4 * nearness(haversine_km(spot, centre))
                    + 0.2 * (1 - price(h) / max(affordable, 1)))
        best = max(within, key=value)
    else:
        best = min(pool, key=price)
    return best, rooms_needed(group, best.room_capacity)


def shortlist(pois: list[POI], client: PlacesClient, base: tuple[float, float], limit: int,
              must_see: set[int], likes: list[set[str]] | None = None) -> list[Place]:
    """Rank by rating and closeness to the hotel, then keep the best `limit`."""
    places = []
    for p in pois:
        f = client.facts(p)
        hours = f.opening_hours or p.opening_hours
        rating = f.rating or p.rating
        score = 0.7 * rating / 5 + 0.3 * nearness(haversine_km((p.lat, p.lng), base))
        places.append(Place(p.id, p.name, p.category, round(score, 4),
                            {d: [(minutes(a), minutes(b)) for a, b in iv] for d, iv in hours.items()},
                            p.visit_min, p.visit_max, p.entry_fee))
    places.sort(key=lambda x: (x.id not in must_see, -x.score, x.id))
    if likes:
        first = [p for p in places if p.id in must_see]
        places = first + take_turns(places[len(first):], likes)
    return places[:max(limit, len(must_see))]
