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


class UserOut(Out):
    id: int
    name: str
    email: str


class TokenOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: UserOut


class InterestOut(BaseModel):
    slug: str
    label: str


class CityOut(BaseModel):
    slug: str
    name: str
    timezone: str
    today: date
    interests: list[InterestOut]
    origins: list[str]


class MetaOut(BaseModel):
    cities: list[CityOut]
    max_trip_days: int
    max_group_size: int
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


class Preferences(BaseModel):
    density: Weight = 0.8
    free_time: Weight = 0.2
    variety: Weight = 0.4
    fewer_transfers: Weight = 1.0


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

    @model_validator(mode="after")
    def _order(self):
        if self.return_date < self.depart_date:
            raise ValueError("Return date must be on or after the departure date")
        self.interests = list(dict.fromkeys(self.interests))
        self.must_see_poi_ids = list(dict.fromkeys(self.must_see_poi_ids))
        return self


class FeasibilityOut(BaseModel):
    feasible: bool
    possible: bool = Field(description="False when no sample service fits the dates and group size at any budget")
    minimum: float | None
    shortfall: float
    mode: str | None
    intercity: float
    hotel: float
    nights: int
    warnings: list[str]


class ModeUnavailable(BaseModel):
    mode: str
    reason: str


class CostLine(BaseModel):
    label: str
    amount: float


class CostGroup(BaseModel):
    key: Literal["intercity", "hotel", "entry", "local"]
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


class PlanSummary(BaseModel):
    id: int
    trip_id: int
    transport_mode: str
    total_cost: float
    within_budget: bool
    remaining: float
    nights: int
    rooms: int
    hotel: HotelOut | None
    outbound: TransportOut
    inbound: TransportOut
    places: list[PlaceOut]
    costs: list[CostGroup]


class PlanOut(PlanSummary):
    budget: float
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
    status: Literal["draft", "confirmed", "completed"]
    confirmed_plan_id: int | None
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


class TransportSwapIn(BaseModel):
    direction: Direction
    option_id: int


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
    reason: str | None


class GuideOut(BaseModel):
    place: PlaceOut
    description: str | None
    description_source: str | None
    photos: GuidePhotos
    street_view: GuideEmbed
    video: GuideEmbed | None = Field(description="null when the Video and Listen feature is off")
    listen: GuideListen | None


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
