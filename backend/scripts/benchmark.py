"""Compare schedulers: python -m scripts.benchmark [--seeds 30] [--out ../docs/benchmark]

Measures CPU time and fitness against the number of days and the number of places, for the genetic algorithm the
app uses, for simulated annealing, for a greedy planner that always picks the best nearby place next, and for the best of
the 30 random schedules the genetic algorithm starts from, and for the genetic algorithm as the base paper describes it.
The genetic algorithm and annealing try about 2,900 changes after their first schedules, the paper's version about 960.
The score is our own and counts long single rides, which the paper's version does not aim for. Rides are therefore
also reported in plain minutes. Writes benchmark.csv, summary.csv and benchmark.png.

Places come from the city's own data file. Counts above that add made-up places: copies of real ones moved a few
kilometres, so they test scale and say nothing about the city. There is no spending limit and no must-see place."""
import argparse
import csv
import json
import os
import random
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import fmean, stdev

from app.clients.base import haversine_km
from app.clients.fixtures import FixtureRoutesClient
from app.config import BACKEND
from app.scheduler.annealing import AnnealingScheduler
from app.scheduler.base import HOTEL, DayWindow, Place, Problem, minutes
from app.scheduler.ga import LONG_HOP, GeneticScheduler, rides
from app.scheduler.greedy import GreedyScheduler
from app.scheduler.paper import PaperScheduler
from app.scheduler.validity import violations
from app.services.budget import Rate
from app.services.filtering import nearness
from app.services.travel import legs_between
from scripts.datafiles import city_folder, load

DAYS, PLACES = [1, 2, 3, 4, 5, 6, 7], [5, 10, 15, 20, 26, 50, 100]
FIXED_DAYS, FIXED_PLACES, GROUP, STEPS = 3, 26, 3, 2900
OUT = BACKEND.parent / "docs" / "benchmark"
MONDAY = date(2027, 1, 4)


class FirstGeneration(GeneticScheduler):
    """The best of the 30 random itineraries the genetic algorithm starts from: shows what evolving them adds."""
    name = "random"

    def __init__(self):
        super().__init__(generations=0)


SCHEDULERS = [GeneticScheduler(), PaperScheduler(), AnnealingScheduler(STEPS), GreedyScheduler(), FirstGeneration()]
LABELS = {"genetic": "Genetic algorithm (ours)", "paper": "Genetic algorithm (base paper)",
          "annealing": "Simulated annealing",
          "greedy": "Greedy: best nearby place next", "random": "Best of 30 random"}
COLOURS = {"genetic": "#007c9e", "paper": "#17302f", "annealing": "#ad451c", "greedy": "#b8860b", "random": "#8b6fb0"}


def make_problem(folder: Path, n_days: int, n_places: int, seed: int) -> Problem:
    """The seed picks which places are on offer, so results do not hang on one lucky set."""
    rng = random.Random(seed)
    city, rows = load(folder / "city.json"), load(folder / "pois.json")["pois"]
    base = (city["hubs"]["train"]["lat"], city["hubs"]["train"]["lng"])
    places, points = {}, {HOTEL: base}
    chosen = rng.sample(rows, min(n_places, len(rows))) + [None] * (n_places - len(rows))
    for i, row in enumerate(chosen, 1):
        r = row or rng.choice(rows)
        move = (0, 0) if row else (rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04))
        points[i] = (r["lat"]["value"] + move[0], r["lng"]["value"] + move[1])
        score = 0.7 * r["rating"]["value"] / 5 + 0.3 * nearness(haversine_km(points[i], base))
        hours = {d: [(minutes(a), minutes(b)) for a, b in spans] for d, spans in r["opening_hours"]["value"].items()}
        place = Place(i, r["slug"], r["category"]["value"], round(score, 4), hours, r["visit_min"]["value"],
                      r["visit_max"]["value"], r["entry_fee"]["value"])
        places[i] = place if row else replace(place, name=f"{r['slug']} (made up)")
    rates = [Rate(r["mode"], r["rate_per_km"], r["min_fare"], r["max_pax"])
             for r in load(folder / "local_rates.json")["rates"]]
    legs = legs_between(points, FixtureRoutesClient(city["fixture_travel"]), rates, GROUP, datetime(2027, 1, 4, 10))
    plan = city["planning"]
    days = [DayWindow(d + 1, MONDAY + timedelta(days=d), minutes(plan["day_start"]), minutes(plan["day_end"]))
            for d in range(n_days)]
    return Problem(places, days, legs, (minutes(plan["lunch_start"]), minutes(plan["lunch_end"])), GROUP)


def measure(folder: Path, sweep: str, n_days: int, n_places: int, seed: int) -> list[dict]:
    """All schedulers on one problem, in one process, so their CPU times are comparable."""
    rows, problem = [], make_problem(folder, n_days, n_places, seed)
    for s in SCHEDULERS:
        start = time.process_time()
        result = s.schedule(problem, seed)
        spent = time.process_time() - start
        if problems := violations(problem, result.schedule):
            raise RuntimeError(f"{s.name} returned an invalid itinerary: {problems}")
        hops = [m for visits in result.schedule for m in rides(problem, visits)]
        rows.append({"sweep": sweep, "days": n_days, "places": n_places, "seed": seed, "scheduler": s.name,
                     "cpu_seconds": round(spent, 4), "fitness": round(result.fitness, 4),
                     "stops": sum(map(len, result.schedule)), "longest_ride": max(hops, default=0),
                     "long_rides": sum(m > LONG_HOP for m in hops), "ride_minutes": sum(hops)})
    return rows


def run(folder: Path, seeds: int, jobs: int = 1, days: list[int] = DAYS, places: list[int] = PLACES) -> list[dict]:
    cases = [("days", d, FIXED_PLACES) for d in days] + [("places", FIXED_DAYS, n) for n in places]
    tasks = [(folder, *case, seed) for case in cases for seed in range(seeds)]
    if jobs == 1:
        return [row for t in tasks for row in measure(*t)]
    with ProcessPoolExecutor(jobs) as pool:
        return [row for rows in pool.map(measure, *zip(*tasks)) for row in rows]


def summarise(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for r in rows:
        groups[r["sweep"], r["days"], r["places"], r["scheduler"]].append(r)

    def spread(rs: list[dict], key: str) -> float:
        return round(stdev([r[key] for r in rs]), 4) if len(rs) > 1 else 0.0
    return [{"sweep": k[0], "days": k[1], "places": k[2], "scheduler": k[3], "runs": len(rs),
             "fitness_mean": round(fmean(r["fitness"] for r in rs), 4), "fitness_sd": spread(rs, "fitness"),
             "cpu_seconds_mean": round(fmean(r["cpu_seconds"] for r in rs), 4), "cpu_seconds_sd": spread(rs, "cpu_seconds"),
             "stops_mean": round(fmean(r["stops"] for r in rs), 2),
             "longest_ride_mean": round(fmean(r["longest_ride"] for r in rs), 1),
             "long_rides_per_day": round(fmean(r["long_rides"] / r["days"] for r in rs), 2),
             "ride_minutes_per_day": round(fmean(r["ride_minutes"] / r["days"] for r in rs), 1)} for k, rs in groups.items()]


def write(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0].keys())
        w.writeheader()
        w.writerows(rows)


def publish(path: Path, summary: list[dict], rows: list[dict]) -> None:
    """The means, and how often the genetic algorithm did better, for the website's Method page."""
    draws = defaultdict(dict)
    for r in rows:
        draws[r["sweep"], r["days"], r["places"], r["seed"]][r["scheduler"]] = float(r["fitness"])
    wins = {s.name: sum(d["genetic"] > d[s.name] for d in draws.values()) for s in SCHEDULERS if s.name != "genetic"}
    keep = ("sweep", "days", "places", "scheduler", "fitness_mean", "fitness_sd", "cpu_seconds_mean", "stops_mean",
            "longest_ride_mean", "long_rides_per_day", "ride_minutes_per_day")
    out = {"runs": summary[0]["runs"], "draws": len(draws), "wins": wins, "rows": [{k: r[k] for k in keep} for r in summary]}
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")


def chart(path: Path, summary: list[dict]) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "text.color": "#17302f", "axes.labelcolor": "#52635f",
                         "xtick.color": "#52635f", "ytick.color": "#52635f", "axes.edgecolor": "#c9c2b2"})
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), sharey="row")
    runs = summary[0]["runs"]
    for col, (sweep, x, title) in enumerate([("days", "days", f"Days ({FIXED_PLACES} places)"),
                                             ("places", "places", f"Places on offer ({FIXED_DAYS} days)")]):
        for row, (key, label) in enumerate([("fitness", "Fitness (higher is better)"),
                                            ("cpu_seconds", "CPU seconds per plan")]):
            ax = axes[row][col]
            for s in SCHEDULERS:
                rs = [r for r in summary if r["sweep"] == sweep and r["scheduler"] == s.name]
                xs, mean, sd = [r[x] for r in rs], [r[f"{key}_mean"] for r in rs], [r[f"{key}_sd"] for r in rs]
                ax.fill_between(xs, [m - e for m, e in zip(mean, sd)], [m + e for m, e in zip(mean, sd)],
                                color=COLOURS[s.name], alpha=0.12, linewidth=0)
                ax.plot(xs, mean, color=COLOURS[s.name], linewidth=2, marker="o", markersize=6,
                        markeredgecolor="white", markeredgewidth=1.5, label=LABELS[s.name])
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(axis="y", color="#ece7db", linewidth=0.8)
            ax.set_axisbelow(True)
            ax.set_xlabel(title)
            if key == "cpu_seconds":
                ax.set_ylim(bottom=0)
            if col == 0:
                ax.set_ylabel(label)
            if sweep == "places":
                ax.axvline(55, color="#9aa5a1", linewidth=1, linestyle=":")
                if row == 0:
                    ax.annotate("some made up beyond 55", (56, 0.03), xycoords=("data", "axes fraction"),
                                color="#52635f", fontsize=9)
    fig.legend(*axes[0][0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.055, 0.94), ncols=3,
               frameon=False)
    fig.suptitle(f"Schedule quality and run time, mean of {runs} runs (band: one standard deviation)",
                 x=0.06, ha="left", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    fig.savefig(path, dpi=150)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--city", default="chennai")
    parser.add_argument("--seeds", type=int, default=30)
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1), help="runs side by side")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = run(city_folder(args.city), args.seeds, args.jobs)
    write(args.out / "benchmark.csv", rows)
    summary = summarise(rows)
    write(args.out / "summary.csv", summary)
    chart(args.out / "benchmark.png", summary)
    if args.out == OUT:
        publish(BACKEND.parent / "frontend" / "src" / "benchmark.json", summary, rows)
    print(f"{len(rows)} runs, every itinerary valid. Results in {args.out}")


if __name__ == "__main__":
    main()
