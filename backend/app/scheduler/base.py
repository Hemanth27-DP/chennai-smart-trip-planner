"""Problem and schedule types shared by every scheduling algorithm. Times are minutes after midnight."""
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

HOTEL = "hotel"  # key of the place each day starts from and returns to
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
STEP = 5


def minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


@dataclass(frozen=True)
class Place:
    id: int
    name: str
    category: str
    score: float  # 0..1
    opening: dict[str, list[tuple[int, int]]]
    visit_min: int
    visit_max: int
    fee: float

    def open_during(self, start: int, end: int, on: date) -> bool:
        return any(o <= start and end <= c for o, c in self.opening.get(WEEKDAYS[on.weekday()], []))


@dataclass(frozen=True)
class Leg:
    minutes: int
    km: float
    cost: float
    vehicles: str


@dataclass(frozen=True)
class DayWindow:
    """When the group is free, measured at the hotel: after arrival and check-in, before leaving for home."""
    day: int
    date: date
    start: int
    end: int


@dataclass(frozen=True, order=True)
class Visit:
    start: int
    end: int
    place_id: int


Schedule = list[list[Visit]]  # one list per DayWindow, in time order


@dataclass(frozen=True)
class Weights:
    density: float = 0.8
    free_time: float = 0.2
    variety: float = 0.4
    fewer_transfers: float = 1.0
    short_hops: float = 0.5  # against single long rides, which the total riding time alone does not catch
    fairness: float = 1.0  # only counts when travellers gave their own interests


@dataclass
class Problem:
    places: dict[int, Place]
    days: list[DayWindow]
    legs: dict[tuple, Leg]  # (from, to) -> Leg, ids are place ids or HOTEL. Missing = no route.
    lunch: tuple[int, int]
    group: int
    spend_cap: float | None = None  # entry fees + local rides; None = no cap
    must_see: frozenset[int] = frozenset()
    weights: Weights = field(default_factory=Weights)
    travellers: tuple[frozenset[str], ...] = ()  # what each traveller likes; empty = one shared set
    max_ride: int | None = None  # longest single ride in minutes; None = any length


@dataclass
class Result:
    schedule: Schedule
    fitness: float


class Scheduler(Protocol):
    name: str

    def schedule(self, problem: Problem, seed: int) -> Result:
        """Return the best schedule found. It must pass validity.violations with no findings."""
        ...
