"""Turn raw travel times into priced legs for one group."""
import math
from datetime import datetime

from ..clients.base import Point, RoutesClient
from ..scheduler.base import Leg
from .budget import Rate, cheapest_ride, describe_vehicles


def legs_between(points: dict, routes: RoutesClient, rates: list[Rate], group: int, depart: datetime) -> dict[tuple, Leg]:
    keys = list(points)
    coords: list[Point] = [points[k] for k in keys]
    by_mode = {r.mode: routes.matrix(coords, r.mode, depart) for r in rates}
    legs = {}
    for i, a in enumerate(keys):
        for j, b in enumerate(keys):
            if a == b:
                continue
            travel = {m: grid[i][j] for m, grid in by_mode.items() if grid[i][j] is not None}
            ride = cheapest_ride(group, {m: t.km for m, t in travel.items()}, rates)
            if ride is None:
                continue
            cost, vehicles = ride
            slowest = max(vehicles, key=lambda m: travel[m].minutes)  # the group arrives with its last vehicle
            legs[a, b] = Leg(math.ceil(travel[slowest].minutes / 5) * 5, travel[slowest].km, round(cost),
                             describe_vehicles(vehicles))
    return legs
