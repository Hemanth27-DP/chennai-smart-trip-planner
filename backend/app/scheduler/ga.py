"""Genetic algorithm after Cena, Console, Micheli and Vernero, "Including the Temporal Dimension in the
Generation of Personalized Itinerary Recommendations", IEEE Access vol. 12, 2024.

From the paper: population 30, one-point crossover (0.8) at the middle event, mutation (0.6),
roulette selection, invalid individuals discarded, fitness = place score x must-see share + weighted preference
heuristics - standard deviation between days.
Our choices: crowding is left out (no reliable data), density is measured against a full day of
VISITS_PER_DAY stops, and the preference terms are oriented so that higher is always better.
Beyond the paper:
- Mutation can also add or remove a stop. The paper only swaps one place for another (PAPER_MOVES).
- Every single ride above LONG_HOP minutes costs points, not only the total riding time.
- Parents are picked by how far they are above the weakest schedule, and there are 60 generations, not 20.
- With several travellers, a plan scores by how much of it each one likes, and by the one who gets the least.
- Each missing must-see place costs points, so the terms above never push one out."""
import random
from statistics import fmean, pstdev

from .base import HOTEL, STEP, Problem, Result, Schedule, Visit
from .validity import fit_visit, spend, violations

VISITS_PER_DAY = 5
MIN_USEFUL_DAY = 120  # a shorter window is left out of the day-balance term
LONG_HOP = 30  # minutes; a ride up to this long costs nothing extra
MISSED_MUST_SEE = 0.5


def rides(p: Problem, visits: list[Visit]) -> list[int]:
    """Minutes of each ride of one day, from the hotel and back to it."""
    stops = [HOTEL, *(v.place_id for v in visits), HOTEL]
    return [p.legs[a, b].minutes for a, b in zip(stops, stops[1:])] if visits else []


def fair_share(p: Problem, s: Schedule) -> float:
    """0 to 1: the mean share of the stops that each traveller likes, averaged with the lowest share."""
    kinds = [p.places[v.place_id].category for day in s for v in day]
    if not kinds or not p.travellers:
        return 0
    shares = [sum(k in likes for k in kinds) / len(kinds) for likes in p.travellers]
    return (fmean(shares) + min(shares)) / 2


def _heuristics(p: Problem, day_visits: Schedule, idx: list[int]) -> float:
    span = sum(max(0, p.days[i].end - p.days[i].start) for i in idx) or 1
    visits = [v for i in idx for v in day_visits[i]]
    hops = [m for i in idx for m in rides(p, day_visits[i])]
    travel = sum(hops)
    too_long = sum(max(0, m - LONG_HOP) for m in hops) / 60 / max(1, len(idx))  # hours per day
    busy = sum(v.end - v.start for v in visits) + travel
    # What a full schedule could hold: scaled to the hours available, never more than the places on offer.
    full = max(1, min(len(p.places), round(VISITS_PER_DAY * span / 720)))
    kinds = {pl.category for pl in p.places.values()}
    w = p.weights
    return (w.density * min(1, len(visits) / full)
            + w.free_time * max(0, 1 - busy / span)
            + w.variety * len({p.places[v.place_id].category for v in visits}) / max(1, min(len(kinds), full))
            + w.fewer_transfers * ((1 - travel / span) if visits else 0)
            + w.short_hops * ((1 - min(1, too_long)) if visits else 0))


def fitness(p: Problem, s: Schedule) -> float:
    def of(idx: list[int], must_share: float) -> float:
        visits = [v for i in idx for v in s[i]]
        score = fmean(p.places[v.place_id].score for v in visits) if visits else 0
        return score * must_share + _heuristics(p, s, idx)

    chosen = {v.place_id for d in s for v in d}
    share = len(chosen & p.must_see) / len(p.must_see) if p.must_see else 1
    idx = [i for i, d in enumerate(p.days) if d.end - d.start >= MIN_USEFUL_DAY]
    total = of(list(range(len(p.days))), share) - MISSED_MUST_SEE * len(p.must_see - chosen)
    total += p.weights.fairness * fair_share(p, s)
    if len(idx) > 1:
        total -= pstdev([of([i], share) for i in idx])
    return total


def random_schedule(p: Problem, rng: random.Random) -> Schedule:
    """Fill each day from the start with random places that fit. May still break a rule, so check it."""
    unused = list(p.places)
    rng.shuffle(unused)
    unused.sort(key=lambda i: i not in p.must_see)
    left = p.spend_cap
    out: Schedule = []
    for w in p.days:
        visits: list[Visit] = []
        prev, prev_end, spent = HOTEL, w.start, 0.0
        for _ in range(rng.randint(1, VISITS_PER_DAY + 1)):
            for pid in unused:
                place = p.places[pid]
                after = prev_end + rng.choice([0, 0, 0, 15, 30])
                v = fit_visit(p, place, w, prev, prev_end, HOTEL, w.end, bounds=(after, w.end),
                              length=rng.randrange(place.visit_min, place.visit_max + 1, STEP))
                if v is None:
                    continue
                if left is not None and spend(p, [[*visits, v]]) > left:
                    continue
                visits.append(v)
                unused.remove(pid)
                prev, prev_end, spent = pid, v.end, spend(p, [visits])
                break
            else:
                break
        if left is not None:
            left -= spent
        out.append(visits)
    return out


def cross(p: Problem, a: Schedule, b: Schedule) -> Schedule:
    """Keep a's events up to its middle one, then take b's events that start later."""
    events = [(d, v) for d, visits in enumerate(a) for v in visits]
    if not events:
        return b
    cut_day, cut = events[(len(events) - 1) // 2]
    return [a[d] if d < cut_day else b[d] if d > cut_day else
            [v for v in a[d] if v.start <= cut.start] + [v for v in b[d] if v.start >= cut.end]
            for d in range(len(p.days))]


def replace_one(p: Problem, s: Schedule, rng: random.Random) -> Schedule:
    """Swap one visit for an unused place in the same gap. Returns s unchanged if it does not fit."""
    spots = [(d, i) for d, visits in enumerate(s) for i in range(len(visits))]
    used = {v.place_id for visits in s for v in visits}
    unused = [i for i in p.places if i not in used]
    if not spots or not unused:
        return s
    d, i = rng.choice(spots)
    place = p.places[rng.choice(unused)]
    w, visits, old = p.days[d], s[d], s[d][i]
    prev, prev_end = (visits[i - 1].place_id, visits[i - 1].end) if i else (HOTEL, w.start)
    nxt, nxt_start = (visits[i + 1].place_id, visits[i + 1].start) if i + 1 < len(visits) else (HOTEL, w.end)
    v = fit_visit(p, place, w, prev, prev_end, nxt, nxt_start, prefer=old.start,
                  length=rng.randrange(place.visit_min, place.visit_max + 1, STEP))
    if v is None:
        return s
    return [visits[:i] + [v] + visits[i + 1:] if k == d else day for k, day in enumerate(s)]


def add_one(p: Problem, s: Schedule, rng: random.Random) -> Schedule:
    """Fit one unused place into a random gap. Returns s unchanged if it does not fit."""
    used = {v.place_id for visits in s for v in visits}
    unused = [i for i in p.places if i not in used]
    if not unused:
        return s
    d = rng.randrange(len(s))
    w, visits, i = p.days[d], s[d], rng.randint(0, len(s[d]))
    prev, prev_end = (visits[i - 1].place_id, visits[i - 1].end) if i else (HOTEL, w.start)
    nxt, nxt_start = (visits[i].place_id, visits[i].start) if i < len(visits) else (HOTEL, w.end)
    place = p.places[rng.choice(unused)]
    v = fit_visit(p, place, w, prev, prev_end, nxt, nxt_start,
                  length=rng.randrange(place.visit_min, place.visit_max + 1, STEP))
    if v is None:
        return s
    return [visits[:i] + [v] + visits[i:] if k == d else day for k, day in enumerate(s)]


def remove_one(p: Problem, s: Schedule, rng: random.Random) -> Schedule:
    spots = [(d, i) for d, visits in enumerate(s) for i in range(len(visits))]
    if not spots:
        return s
    d, i = rng.choice(spots)
    return [day[:i] + day[i + 1:] if k == d else day for k, day in enumerate(s)]


PAPER_MOVES = {replace_one: 1}
MOVES = {replace_one: 2, add_one: 2, remove_one: 1}


def mutate(p: Problem, s: Schedule, rng: random.Random, moves: dict) -> Schedule:
    return rng.choices(list(moves), list(moves.values()))[0](p, s, rng)


class GeneticScheduler:
    name = "genetic"

    def __init__(self, population: int = 30, generations: int = 60, crossover: float = 0.8, mutation: float = 0.6,
                 moves: dict = MOVES):
        self.population, self.generations = population, generations
        self.crossover, self.mutation, self.moves = crossover, mutation, moves

    def schedule(self, problem: Problem, seed: int) -> Result:
        rng = random.Random(seed)
        pop: dict[tuple, tuple[float, Schedule]] = {}

        def consider(s: Schedule) -> None:
            key = tuple(map(tuple, s))
            if key not in pop and not violations(problem, s):
                pop[key] = (fitness(problem, s), s)

        for _ in range(self.population * 5):
            if len(pop) >= self.population:
                break
            consider(random_schedule(problem, rng))
        consider([[] for _ in problem.days])  # staying in is always valid, so there is always an answer
        ranked = self._rank(pop)
        for _ in range(self.generations):
            parents = ranked
            for _ in range(self.population):
                a, b = self._roulette(parents, rng), self._roulette(parents, rng)
                child = cross(problem, a, b) if rng.random() < self.crossover else a
                consider(child)
                if rng.random() < self.mutation:
                    consider(mutate(problem, child, rng, self.moves))
            ranked = self._rank(pop)
            pop = {tuple(map(tuple, s)): (f, s) for f, s in ranked}
        best = ranked[0]
        return Result(best[1], best[0])

    def _rank(self, pop: dict) -> list[tuple[float, Schedule]]:
        return sorted(pop.values(), key=lambda x: -x[0])[: self.population]

    @staticmethod
    def _roulette(ranked: list[tuple[float, Schedule]], rng: random.Random) -> Schedule:
        low = ranked[-1][0]
        return rng.choices([s for _, s in ranked], [f - low + 1e-6 for f, _ in ranked])[0]
