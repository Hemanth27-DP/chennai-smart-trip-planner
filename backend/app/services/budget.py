"""Money rules. Pure functions, no database."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Rate:
    mode: str
    rate_per_km: float
    min_fare: float
    max_pax: int
    max_km: float | None = None

    def fare(self, km: float) -> float:
        return max(self.min_fare, self.rate_per_km * km)


def rooms_needed(group: int, capacity: int) -> int:
    return math.ceil(group / capacity)


def cheapest_ride(group: int, km: dict[str, float], rates: list[Rate]) -> tuple[float, dict[str, int]] | None:
    """Cheapest mix of vehicles that seats everyone. km holds the distance for each mode with a route."""
    usable = [r for r in rates if r.mode in km and (r.max_km is None or km[r.mode] <= r.max_km)]
    best: list[tuple[float, dict[str, int]] | None] = [(0.0, {})] + [None] * group
    for seats in range(1, group + 1):
        for r in usable:
            before = best[max(0, seats - r.max_pax)]
            if before is None:
                continue
            cost = before[0] + r.fare(km[r.mode])
            if best[seats] is None or cost < best[seats][0] - 1e-9:
                best[seats] = (cost, before[1] | {r.mode: before[1].get(r.mode, 0) + 1})
    return best[group]


def describe_vehicles(vehicles: dict[str, int]) -> str:
    return " + ".join(f"{n} {m}{'s' if n > 1 else ''}" for m, n in vehicles.items())
