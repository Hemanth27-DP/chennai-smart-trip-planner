"""The lowest price of a trip while the form is still being filled in."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import clock
from ..models import City, Hotel, Trip
from ..schemas import QuoteIn, QuoteMode, QuoteOut, QuoteTier
from .journeys import cheapest_trip
from .planner import MODE_ORDER, local_rates, transport_for
from .tiers import TIERS
from .trips import date_problem, date_warnings


def quote(db: Session, data: QuoteIn) -> QuoteOut:
    city = db.scalar(select(City).filter_by(slug=data.city))
    if city is None or data.origin not in [o["name"] for o in city.origins]:
        raise HTTPException(422, "We don't cover that journey yet.")
    empty = {"minimum": None, "mode": None, "nights": 0, "modes": [], "tiers": []}
    now = clock.now_in(city.timezone)
    problem = date_problem(data, now)
    if problem:
        return QuoteOut(**empty, problem=problem, warnings=[])
    trip = Trip(city=city, city_id=city.id, **data.model_dump(exclude={"city"}))  # never added to the session
    options = transport_for(db, trip)
    hotels = list(db.scalars(select(Hotel).filter_by(city_id=city.id)))
    rates = local_rates(db, trip)
    present = {o.mode for o in options}
    modes = []
    for mode in [m for m in MODE_ORDER if m in present] + sorted(present - set(MODE_ORDER)):
        b = cheapest_trip(trip, options, hotels, rates, mode)
        modes.append(QuoteMode(mode=mode, minimum=b and b["minimum"], travel=b["intercity"] if b else 0,
                               hotel=b["hotel"] if b else 0, local=b["local"] if b else 0,
                               nights=b["nights"] if b else 0))
    best = min((m for m in modes if m.minimum is not None), key=lambda m: m.minimum, default=None)
    if best is None:
        return QuoteOut(**empty | {"modes": modes}, warnings=[],
                        problem="None of our trains, buses or flights fit these dates and this group size.")
    tiers = []
    for t in TIERS:
        b = cheapest_trip(trip, options, [h for h in hotels if h.tier == t.slug], rates)
        if b:
            tiers.append(QuoteTier(tier=t.slug, minimum=b["minimum"]))
    return QuoteOut(minimum=best.minimum, mode=best.mode, nights=best.nights, modes=modes, tiers=tiers, problem=None,
                    warnings=date_warnings(data, now))
