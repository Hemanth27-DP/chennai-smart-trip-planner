"""The API contract. Frozen in docs/openapi.json at the end of Phase 2."""
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

HHMM = Annotated[str, StringConstraints(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")]
Tier = Literal["any", "budget", "mid", "premium"]
Direction = Literal["outbound", "return"]
Weight = Annotated[float, Field(ge=0, le=1)]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class SignupIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class VerifyIn(LoginIn):
    code: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{6}$")]


class CodeSentOut(BaseModel):
    email: str
    sent: bool = Field(description="False = email isn't set up on this server, so the code is in this answer")
    code: str | None


class UserOut(Out):
    id: int
    name: str
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class OriginOut(BaseModel):
    name: str
    state: str


class InterestOut(BaseModel):
    slug: str
    label: str


class HotelTierOut(BaseModel):
    slug: str
    label: str
    price_from: float
    price_below: float | None = Field(description="null = no upper limit")
    about: str


class CityOut(BaseModel):
    slug: str
    name: str
    timezone: str
    today: date
    tagline: str
    photo_url: str | None
    lat: float
    lng: float
    place_count: int
    interests: list[InterestOut]
    origins: list[OriginOut]


class MetaOut(BaseModel):
    cities: list[CityOut]
    max_trip_days: int
    max_group_size: int
    hotel_tiers: list[HotelTierOut]
    feature_video_listen: bool
    live_places: bool
    live_routes: bool


class PhotoOut(Out):
    url: str
    thumb_url: str | None = Field(default=None, description="Small version for cards")
    caption: str | None = None
    author: str
    author_url: str | None = Field(description="Where the photo or its author can be found")
    source: str
    licence: str | None = None
    licence_url: str | None = None


class ClipOut(Out):
    """Plays without sound first, with a button to turn the sound on."""
    kind: Literal["file", "youtube"]
    src: str = Field(description="file: address of the video. youtube: the video's id")
    title: str
    author: str | None
    source: str
    source_url: str
    licence: str | None
    licence_url: str | None


class PlaceOut(Out):
    id: int
    name: str
    category: str
    area: str = Field(description="Part of the city, for browsing")
    lat: float
    lng: float
    entry_fee: float
    visit_min: int
    visit_max: int
    verified: bool = Field(description="False while the seed values are unverified")
    photo: PhotoOut | None = Field(description="Cover photo, freely licensed; the credit must be shown")
    clip: ClipOut | None = Field(description="Short video, when we have one")


class Preferences(BaseModel):
    density: Weight = 0.8
    free_time: Weight = 0.2
    variety: Weight = 0.4
    fewer_transfers: Weight = 1.0
    short_hops: Weight = 0.5


class Traveller(BaseModel):
    """One person's own likes and dislikes. A name or nickname is only a label for the plan."""
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    interests: list[str] = Field(min_length=1)
    avoid: list[str] = []


class TripIn(BaseModel):
    city: str = "chennai"
    origin: str
    depart_date: date
    depart_time: HHMM = "08:00"
    return_date: date
    return_time: HHMM = "21:00"
    group_size: int = Field(ge=1, le=12)
    budget: float = Field(gt=0, le=10_000_000)
    interests: list[str] = Field(min_length=1)
    must_see_poi_ids: list[int] = Field(default=[], max_length=5)
    hotel_tier: Tier = "any"
    preferences: Preferences = Preferences()
    avoid_categories: list[str] = Field(default=[], description="Types of place that are never planned or offered")
    avoid_poi_ids: list[int] = Field(default=[], max_length=20)
    max_ride_min: int | None = Field(default=None, ge=15, le=240, description="Longest single ride. null = any length")
    travellers: list[Traveller] = Field(default=[], max_length=12, description=(
        "Leave empty for one shared set of interests. Otherwise interests is worked out from these: "
        "everything someone likes and nobody avoids"))

    @model_validator(mode="after")
    def _order(self):
        if self.return_date < self.depart_date:
            raise ValueError("Return date must be on or after the departure date")
        self.interests = list(dict.fromkeys(self.interests))
        self.must_see_poi_ids = list(dict.fromkeys(self.must_see_poi_ids))
        self.avoid_categories = list(dict.fromkeys(self.avoid_categories))
        self.avoid_poi_ids = list(dict.fromkeys(self.avoid_poi_ids))
        if self.travellers:
            self._merge_travellers()
        elif set(self.interests) & set(self.avoid_categories):
            raise ValueError("The same type of place is on both your like list and your avoid list")
        if set(self.must_see_poi_ids) & set(self.avoid_poi_ids):
            raise ValueError("The same place is on both your must-see list and your avoid list")
        return self

    def _merge_travellers(self) -> None:
        if not 2 <= len(self.travellers) <= self.group_size:
            raise ValueError("Give interests for at least two travellers, and no more than your group size")
        if len({t.name.lower() for t in self.travellers}) < len(self.travellers):
            raise ValueError("Give each traveller a different name")
        refused = {c for t in self.travellers for c in t.avoid} | set(self.avoid_categories)
        for t in self.travellers:
            if set(t.interests) & set(t.avoid):
                raise ValueError(f"{t.name} has the same type of place under likes and avoids")
            if set(t.interests) <= refused:
                raise ValueError(f"Everything {t.name} likes is on an avoid list. Add another interest for {t.name}")
        self.interests = list(dict.fromkeys(c for t in self.travellers for c in t.interests if c not in refused))


class FeasibilityOut(BaseModel):
    feasible: bool
    possible: bool = Field(description="False when no sample service fits the dates and group size at any budget")
    minimum: float | None
    shortfall: float
    mode: str | None
    intercity: float
    hotel: float
    local: float = Field(description="Estimated rides between the station or airport and the hotel, both ways")
    nights: int
    warnings: list[str]


class QuoteIn(BaseModel):
    """What the form knows so far. No account is needed and nothing is saved."""
    city: str = "chennai"
    origin: str
    depart_date: date
    depart_time: HHMM = "08:00"
    return_date: date
    return_time: HHMM = "21:00"
    group_size: int = Field(ge=1, le=12)


class QuoteMode(BaseModel):
    mode: str
    minimum: float | None = Field(description="null = no service fits")
    travel: float
    hotel: float
    local: float
    nights: int


class QuoteTier(BaseModel):
    tier: str
    minimum: float


class QuoteOut(BaseModel):
    """The least this trip can cost: round trip, rooms and rides to and from the hotel. Sightseeing comes on top."""
    minimum: float | None
    mode: str | None
    nights: int
    modes: list[QuoteMode]
    tiers: list[QuoteTier] = Field(description="The minimum when the hotel has to be in this class")
    problem: str | None
    warnings: list[str]


class ModeUnavailable(BaseModel):
    mode: str
    reason: str


class CostLine(BaseModel):
    label: str
    amount: float


class CostGroup(BaseModel):
    key: Literal["out", "to_hotel", "hotel", "entry", "local", "to_station", "back"]
    label: str
    amount: float
    is_estimate: bool
    is_sample: bool
    lines: list[CostLine]


class HotelOut(Out):
    id: int
    name: str
    area: str
    tier: str
    price_per_night: float
    room_capacity: int
    breakfast_included: bool


class TransportOut(BaseModel):
    id: int
    mode: str
    direction: Direction
    departs: datetime
    arrives: datetime
    price_pp: float
    name: str = Field(description="Train number and name, when known")
    fare_class: str = Field(description="What the price buys, for example Sleeper or Non-AC seat")
    source: Literal["sample", "timetable"] = Field(description="Where the times come from. Prices are always samples")


class ItemOut(Out):
    id: int
    day: int = Field(description="0 = travelling before Day 1")
    start: datetime = Field(description="Wall-clock time in the city, no offset")
    end: datetime
    type: Literal["poi", "transfer", "rest", "hotel", "intercity"]
    label: str
    detail: str
    cost: float
    is_estimate: bool
    is_lunch: bool
    poi: PlaceOut | None


class TravellerShare(BaseModel):
    """How much of the plan suits one traveller."""
    name: str
    interests: list[str]
    liked: int = Field(description="Stops of a type this traveller likes")
    stops: int


class PlanSummary(BaseModel):
    id: int
    trip_id: int
    transport_mode: str
    total_cost: float
    within_budget: bool
    edited: bool
    remaining: float
    nights: int
    rooms: int
    hotel: HotelOut | None
    outbound: TransportOut
    inbound: TransportOut
    places: list[PlaceOut]
    costs: list[CostGroup]
    travellers: list[TravellerShare] = Field(description="Empty when the group shares one set of interests")


class PlanCheck(BaseModel):
    """One rule, worked out again from the finished plan and not taken from the scheduler."""
    key: Literal["open", "length", "travel", "order", "avoid", "budget"]
    ok: bool
    problems: list[str]


class ChangeOut(BaseModel):
    """A replan made during the trip."""
    at: datetime
    text: str


class PlanOut(PlanSummary):
    changes: list[ChangeOut]
    checks: list[PlanCheck]
    budget: float
    group_size: int
    trip_status: Literal["draft", "confirmed", "completed"]
    items: list[ItemOut]


class TripOut(BaseModel):
    id: int
    city: str
    city_name: str
    origin: str
    depart_date: date
    depart_time: str
    return_date: date
    return_time: str
    group_size: int
    budget: float
    interests: list[str]
    must_see_poi_ids: list[int]
    hotel_tier: Tier
    preferences: Preferences
    avoid_categories: list[str]
    avoid_poi_ids: list[int]
    max_ride_min: int | None
    travellers: list[Traveller]
    status: Literal["draft", "confirmed", "completed"]
    confirmed_plan_id: int | None
    booked: bool = Field(description="Every step of the booking checklist is ticked")
    created_at: datetime


class TripDetail(TripOut):
    feasibility: FeasibilityOut
    plans: list[PlanSummary]
    unavailable_modes: list[ModeUnavailable]


class Alternative(BaseModel):
    poi: PlaceOut
    start: datetime
    end: datetime
    travel_minutes: int
    cost_change: float
    matches: bool = Field(description="It is one of the traveller's interests")
    over_budget: bool = Field(description="Choosing it takes the trip over the budget")
    rearranges: bool = Field(description="Other stops that day move to make room")


class AlternativesOut(BaseModel):
    options: list[Alternative]
    reason: str | None = Field(description="Why the list is empty")


class SwapIn(BaseModel):
    poi_id: int


class TransportChoice(BaseModel):
    option: TransportOut
    selected: bool
    fits: bool
    reason: str | None
    cost_change: float
    over_budget: bool
    rearranges: bool = Field(description="The days are arranged again around the new times")
    drops: list[str] = Field(description="Places that no longer fit")
    nights: int


class TransportSwapIn(BaseModel):
    direction: Direction
    option_id: int


class ModeChoice(BaseModel):
    """Travelling both ways by this kind of transport."""
    mode: str
    selected: bool
    reason: str | None = Field(description="Why it can't be chosen")
    total: float | None = None
    cost_change: float = 0
    over_budget: bool = False
    outbound: TransportOut | None = None
    inbound: TransportOut | None = None
    nights: int = 0
    places: int = 0
    drops: list[str] = []


class ModeSwapIn(BaseModel):
    mode: str


class HotelChoice(BaseModel):
    hotel: HotelOut
    rooms: int
    selected: bool
    cost_change: float
    over_budget: bool
    drops: list[str]


class HotelSwapIn(BaseModel):
    hotel_id: int


class AddChoice(BaseModel):
    poi: PlaceOut
    matches: bool
    day: int | None = Field(description="Day it fits without moving anything. null = a day has to be rearranged")
    cost_change: float | None
    over_budget: bool


class TodayOut(BaseModel):
    """Where the group should be now, by the clock. Nobody's position is tracked."""
    phase: Literal["before", "during", "after"]
    practice: bool = Field(description="True = the trip hasn't started or this plan isn't chosen, so nothing can be saved")
    now: datetime = Field(description="Wall-clock time in the city")
    first: datetime = Field(description="Arrival in the city")
    last: datetime = Field(description="Departure from the city")
    day: int | None
    here: str | None = Field(description="The last stop that has started today")
    next: ItemOut | None
    ahead: list[ItemOut] = Field(description="Places still to come today, which can be skipped")


class ReplanIn(BaseModel):
    kind: Literal["late", "skip"]
    minutes: int = Field(default=30, ge=5, le=480, description="How late the group is. Only for late")
    item_id: int | None = Field(default=None, description="The stop to leave out. Only for skip")
    at: datetime | None = Field(default=None, description=(
        "Practice: the moment to pretend it is. Saving: `now` from the preview"))
    save: bool = False

    @model_validator(mode="after")
    def _plain(self):
        if self.at is not None and self.at.tzinfo is not None:
            raise ValueError("Use the time in the city, without an offset")
        if self.kind == "skip" and self.item_id is None:
            raise ValueError("Choose the stop to skip")
        return self


class ReplanStop(BaseModel):
    start: datetime
    end: datetime
    type: Literal["poi", "transfer", "rest", "hotel", "intercity"]
    label: str
    detail: str
    cost: float
    state: Literal["past", "same", "moved", "new"]


class MovedStop(BaseModel):
    label: str
    was: datetime
    now: datetime


class ReplanOut(BaseModel):
    practice: bool
    saved: bool
    now: datetime
    day: int
    unchanged: bool = Field(description="The rest of the day still works as planned")
    items: list[ReplanStop]
    moved: list[MovedStop]
    dropped: list[str]
    added: list[str]
    cost_change: float
    warning: str | None


class DetailLine(BaseModel):
    label: str
    value: str


class BookingStepOut(Out):
    id: int
    kind: Literal["outbound", "return", "hotel"]
    label: str
    vendor: str
    deep_link: str
    prefilled: bool = Field(description="False = the vendor's search page opens empty; show details to copy")
    details: list[DetailLine]
    done: bool


class BookingOut(BaseModel):
    trip: TripOut
    plan: PlanSummary
    steps: list[BookingStepOut]


class StepPatch(BaseModel):
    done: bool


class ReminderOut(Out):
    id: int
    trip_id: int
    kind: Literal["trip_tomorrow", "check_in_today"]
    due_on: date
    message: str


class GuidePhotos(BaseModel):
    items: list[PhotoOut]
    reason: str | None


class GuideEmbed(BaseModel):
    embed_url: str | None
    reason: str | None


class AudioTrack(BaseModel):
    language: Literal["en", "ta", "hi"]
    language_label: str
    url: str
    script_text: str
    script_source: str


class GuideListen(BaseModel):
    tracks: list[AudioTrack]


class GuideOut(BaseModel):
    """A part that has nothing to show is null, or says why when the reason is about the place itself."""
    place: PlaceOut
    opening_hours: dict[str, list[tuple[str, str]]] = Field(description="Opening and closing times by weekday, mon to sun")
    description: str | None
    description_source: str | None
    photos: GuidePhotos
    street_view: GuideEmbed | None = Field(description="null when 360° views are not set up here")
    video: GuideEmbed | None = Field(description="null when there is no video or the feature is off")
    listen: GuideListen | None = Field(description="null when nothing is recorded or the feature is off")


class ErrorOut(BaseModel):
    detail: str


Rating = Annotated[int, Field(ge=1, le=5, description="1 = strongly disagree, 5 = strongly agree")]


class FeedbackIn(Out):
    easy: Rating
    interests: Rating
    realistic: Rating
    costs: Rating
    reuse: Rating
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
