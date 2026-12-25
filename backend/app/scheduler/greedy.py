"""The simple way to fill a day: always go to the best place that can be reached soonest. It never looks back.
It exists for comparison (scripts/benchmark.py). The app itself schedules with the genetic algorithm only."""
from .base import HOTEL, STEP, Problem, Result, Schedule, Visit
from .ga import fitness
from .validity import fit_visit, spend


class GreedyScheduler:
    name = "greedy"

    def schedule(self, problem: Problem, seed: int = 0) -> Result:
        p, unused, out = problem, set(problem.places), []
        for w in p.days:
            visits: list[Visit] = []
            prev, prev_end = HOTEL, w.start
            while True:
                offers = []
                for i in unused:
                    place = p.places[i]
                    usual = (place.visit_min + place.visit_max) // 2 // STEP * STEP
                    v = fit_visit(p, place, w, prev, prev_end, HOTEL, w.end, length=max(place.visit_min, usual))
                    if v and (p.spend_cap is None or spend(p, [*out, [*visits, v]]) <= p.spend_cap):
                        lost = v.start - prev_end  # riding and waiting
                        offers.append((i in p.must_see, place.score / (1 + lost / 60), -i, v))
                if not offers:
                    break
                best = max(offers)[-1]
                visits.append(best)
                unused.remove(best.place_id)
                prev, prev_end = best.place_id, best.end
            out.append(visits)
        schedule: Schedule = out
        return Result(schedule, fitness(p, schedule))
