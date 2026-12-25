import itertools

import pytest

from app.services.budget import Rate, cheapest_ride, rooms_needed

BIKE, AUTO, CAB = Rate("bike", 9, 30, 1), Rate("auto", 18, 50, 3), Rate("cab", 24, 110, 4)
RATES = [BIKE, AUTO, CAB]


@pytest.mark.parametrize("group,capacity,rooms", [(1, 3, 1), (3, 3, 1), (4, 3, 2), (7, 2, 4)])
def test_rooms(group, capacity, rooms):
    assert rooms_needed(group, capacity) == rooms


def test_minimum_fare_applies():
    assert AUTO.fare(1) == 50 and AUTO.fare(10) == 180


@pytest.mark.parametrize("group", range(1, 13))
@pytest.mark.parametrize("km", [0.5, 4, 12, 40])
def test_cheapest_ride_matches_brute_force(group, km):
    cost, vehicles = cheapest_ride(group, dict.fromkeys(["bike", "auto", "cab"], km), RATES)
    brute = min(b * BIKE.fare(km) + a * AUTO.fare(km) + c * CAB.fare(km)
                for b, a, c in itertools.product(range(13), range(5), range(4)) if b + 3 * a + 4 * c >= group)
    assert cost == pytest.approx(brute)
    assert sum(n * next(r for r in RATES if r.mode == m).max_pax for m, n in vehicles.items()) >= group


def test_modes_without_a_route_are_skipped():
    assert cheapest_ride(1, {"cab": 2}, RATES)[1] == {"cab": 1}
    assert cheapest_ride(1, {}, RATES) is None
