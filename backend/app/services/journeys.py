"""Pair outbound and return services, work out nights, and find the cheapest possible trip."""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from ..clients.base import haversine_km
from ..models import City, Hotel, TransportOption, Trip
from ..scheduler.base import minutes
from .budget import Rate, cheapest_ride, rooms_needed

CLOSE_ENOUGH = 240  # minutes either side of the requested time


def at(day: date, hhmm: str) -> datetime:
    return datetime.combine(day, time()) + timedelta(minutes=minutes(hhmm))


@dataclass(frozen=True)
class Journey:
    out: TransportOption
    back: TransportOption
    out_dep: datetime
    out_arr: datetime
    back_dep: datetime
    back_arr: datetime

    @property
    def nights(self) -> int:
        first = self.out_arr.date() - timedelta(days=1 if self.out_arr.hour < 5 else 0)
        return max(0, (self.back_dep.date() - first).days)

    def fare(self, group: int) -> float:
        return (self.out.price_pp + self.back.price_pp) * group


def journey(trip: Trip, out: TransportOption, back: TransportOption) -> Journey:
    return Journey(out, back, at(trip.depart_date, out.dep),
                   at(trip.depart_date + timedelta(days=out.arr_day_offset), out.arr),
                   at(trip.return_date, back.dep),
                   at(trip.return_date + timedelta(days=back.arr_day_offset), back.arr))


def usable(j: Journey, city: City) -> bool:
    """Leaves time to arrive, check in and get back for departure."""
    plan = city.planning
    gap = (j.back_dep - j.out_arr).total_seconds() / 60
    return gap >= plan["checkin_buffer_min"] + city.hubs[j.back.mode]["departure_buffer_min"] + 60


def candidates(options: list[TransportOption], wanted: str, group: int) -> list[TransportOption]:
    """Services with enough seats near the requested time, cheapest first. If none is near, the nearest."""
    seated = [o for o in options if o.seats >= group]

    def off(o):
        return abs(minutes(o.dep) - minutes(wanted))
    near = [o for o in seated if off(o) <= CLOSE_ENOUGH]
    return sorted(near, key=lambda o: (o.price_pp, off(o))) or sorted(seated, key=off)[:1]


def best_journey(trip: Trip, options: list[TransportOption], mode: str) -> Journey | None:
    side = {d: candidates([o for o in options if o.mode == mode and o.direction == d], wanted, trip.group_size)
            for d, wanted in (("outbound", trip.depart_time), ("return", trip.return_time))}
    pairs = (journey(trip, o, b) for o in side["outbound"] for b in side["return"])
    # The cheapest pair. Between equal fares, the one that leaves the most time in the city.
    return min((j for j in pairs if usable(j, trip.city)),
               key=lambda j: (j.fare(trip.group_size), j.out_arr - j.back_dep), default=None)


def cheapest_trip(trip: Trip, options: list[TransportOption], hotels: list[Hotel], rates: list[Rate],
                  mode: str | None = None) -> dict | None:
    """The least anyone could pay: round trip, the cheapest rooms, and the rides between the station and the hotel.
    The hotel ride matters because the nearest station or airport can be hours away. Entry fees come on top."""
    group, city, best = trip.group_size, trip.city, None
    factor = city.fixture_travel["road_factor"]
    outs = [o for o in options if o.direction == "outbound" and o.seats >= group]
    backs = [o for o in options if o.direction == "return" and o.seats >= group]

    def rides(hub: dict, h: Hotel) -> float:
        km = haversine_km((hub["lat"], hub["lng"]), (h.lat, h.lng)) * factor
        ride = cheapest_ride(group, {r.mode: km for r in rates}, rates)
        return round(ride[0]) * 2 if ride else 0
    stays = {m: [(h.price_per_night * rooms_needed(group, h.room_capacity), rides(hub, h)) for h in hotels]
             for m, hub in city.hubs.items()}
    for o in outs:
        for b in backs:
            if o.mode != b.mode or mode not in (None, o.mode):
                continue
            j = journey(trip, o, b)
            if not usable(j, city) or (j.nights and not hotels):
                continue
            nightly, local = min(stays[o.mode], key=lambda s: s[0] * j.nights + s[1]) if j.nights else (0, 0)
            hotel = j.nights * nightly
            total = j.fare(group) + hotel + local
            if best is None or total < best["minimum"]:
                best = {"minimum": total, "mode": o.mode, "intercity": j.fare(group), "hotel": hotel, "local": local,
                        "nights": j.nights}
    return best
