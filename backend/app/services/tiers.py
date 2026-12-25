"""How hotels are put into classes: by the price of one room for one night. A test keeps the data files to it."""
from ..schemas import HotelTierOut

TIERS = [
    HotelTierOut(slug="budget", label="Budget", price_from=0, price_below=2000,
                 about="Simple, clean rooms. Breakfast is usually extra."),
    HotelTierOut(slug="mid", label="Mid-range", price_from=2000, price_below=4500,
                 about="More space and comfort. Breakfast is usually included."),
    HotelTierOut(slug="premium", label="Premium", price_from=4500, price_below=None,
                 about="The best rooms and service we list. Breakfast is included."),
]


def tier_of(price_per_night: float) -> str:
    return next(t.slug for t in TIERS if t.price_below is None or price_per_night < t.price_below)
