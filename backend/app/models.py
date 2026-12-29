"""Database tables. Plan and transport times are wall-clock times in the city's timezone."""
from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(255))
    # New accounts start as False. The default covers accounts made before email codes existed.
    email_verified: Mapped[bool] = mapped_column(Boolean, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class EmailCode(Base):
    """The latest sign-up code sent to a user. Only a keyed hash of the code is kept."""
    __tablename__ = "email_codes"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    sent_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    tries: Mapped[int] = mapped_column(Integer, default=0)


class SeedState(Base):
    """Fingerprint of the data files already loaded, so changed files are loaded again at the next start."""
    __tablename__ = "seed_state"
    id: Mapped[int] = mapped_column(primary_key=True)
    digest: Mapped[str] = mapped_column(String(64))


class City(Base):
    """Everything city-specific lives in this row, so adding a city needs no code."""
    __tablename__ = "cities"
    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    timezone: Mapped[str] = mapped_column(String(40))
    country: Mapped[str] = mapped_column(String(60))
    interests: Mapped[list] = mapped_column(JSON)
    hubs: Mapped[dict] = mapped_column(JSON)
    planning: Mapped[dict] = mapped_column(JSON)
    fixture_travel: Mapped[dict] = mapped_column(JSON)
    origins: Mapped[list] = mapped_column(JSON)
    tagline: Mapped[str] = mapped_column(String(200), server_default="")
    lat: Mapped[float] = mapped_column(Float, server_default="0")
    lng: Mapped[float] = mapped_column(Float, server_default="0")
    position: Mapped[int] = mapped_column(Integer, server_default="0")  # order in lists
    cover: Mapped[str] = mapped_column(String(80), server_default="")  # the place whose photo stands for the city


class POI(Base):
    __tablename__ = "pois"
    id: Mapped[int] = mapped_column(primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"), index=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True)
    place_id: Mapped[str | None] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(160))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    category: Mapped[str] = mapped_column(String(40), index=True)
    area: Mapped[str] = mapped_column(String(60))  # part of the city, for browsing
    rating: Mapped[float] = mapped_column(Float)
    opening_hours: Mapped[dict] = mapped_column(JSON)  # {"mon": [["06:00", "12:00"], ...], ...}
    visit_min: Mapped[int] = mapped_column(Integer)
    visit_max: Mapped[int] = mapped_column(Integer)
    entry_fee: Mapped[float] = mapped_column(Float)
    photo_refs: Mapped[list] = mapped_column(JSON, default=list)  # our own licensed photos, cover first
    description_text: Mapped[str | None] = mapped_column(Text)
    description_source: Mapped[str | None] = mapped_column(String(255))
    street_view_ok: Mapped[bool | None] = mapped_column(Boolean)  # None = nobody has checked yet
    youtube_embed_id: Mapped[str | None] = mapped_column(String(20))
    clip_ref: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # our own licensed video, if any
    verified: Mapped[bool] = mapped_column(Boolean, default=False)

    @property
    def clip(self) -> dict | None:
        """A short video: a free file kept with the data if there is one, otherwise the YouTube video."""
        if self.clip_ref or not self.youtube_embed_id:
            return self.clip_ref
        return {"kind": "youtube", "src": self.youtube_embed_id, "title": self.name, "author": None,
                "source": "YouTube", "source_url": f"https://www.youtube.com/watch?v={self.youtube_embed_id}",
                "licence": None, "licence_url": None}

    @property
    def photo(self) -> dict | None:
        return self.photo_refs[0] if self.photo_refs else None


class PlaceAudio(Base):
    __tablename__ = "place_audio"
    __table_args__ = (UniqueConstraint("poi_id", "language"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    poi_id: Mapped[int] = mapped_column(ForeignKey("pois.id"), index=True)
    language: Mapped[str] = mapped_column(String(5))
    script_text: Mapped[str] = mapped_column(Text)
    script_source: Mapped[str] = mapped_column(String(255))
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    blob_url: Mapped[str | None] = mapped_column(String(500))
    generated_at: Mapped[datetime | None] = mapped_column(DateTime)


class Hotel(Base):
    __tablename__ = "hotels"
    __table_args__ = (UniqueConstraint("city_id", "name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"), index=True)
    name: Mapped[str] = mapped_column(String(160))
    area: Mapped[str] = mapped_column(String(80))
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    tier: Mapped[str] = mapped_column(String(20))
    price_per_night: Mapped[float] = mapped_column(Float)
    room_capacity: Mapped[int] = mapped_column(Integer)
    breakfast_included: Mapped[bool] = mapped_column(Boolean)


class TransportOption(Base):
    __tablename__ = "transport_options"
    __table_args__ = (UniqueConstraint("city_id", "origin", "mode", "direction", "dep"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"), index=True)
    origin: Mapped[str] = mapped_column(String(80), index=True)
    mode: Mapped[str] = mapped_column(String(20))
    direction: Mapped[str] = mapped_column(String(10))  # outbound | return
    dep: Mapped[str] = mapped_column(String(5))
    arr: Mapped[str] = mapped_column(String(5))
    arr_day_offset: Mapped[int] = mapped_column(Integer)
    price_pp: Mapped[float] = mapped_column(Float)
    seats: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(120), server_default="")  # train number and name, when known
    fare_class: Mapped[str] = mapped_column(String(40), server_default="")  # what the price buys: Sleeper, AC sleeper...
    source: Mapped[str] = mapped_column(String(20), server_default="sample")  # where the times come from: sample | timetable


class LocalRate(Base):
    __tablename__ = "local_rates"
    __table_args__ = (UniqueConstraint("city_id", "mode"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"), index=True)
    mode: Mapped[str] = mapped_column(String(20))
    rate_per_km: Mapped[float] = mapped_column(Float)
    min_fare: Mapped[float] = mapped_column(Float)
    max_pax: Mapped[int] = mapped_column(Integer)
    max_km: Mapped[float | None] = mapped_column(Float)  # longest ride people take in it; null = any distance


class Trip(Base):
    __tablename__ = "trips"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"))
    origin: Mapped[str] = mapped_column(String(80))
    depart_date: Mapped[date] = mapped_column(Date)
    depart_time: Mapped[str] = mapped_column(String(5))
    return_date: Mapped[date] = mapped_column(Date)
    return_time: Mapped[str] = mapped_column(String(5))
    group_size: Mapped[int] = mapped_column(Integer)
    budget: Mapped[float] = mapped_column(Float)
    interests: Mapped[list] = mapped_column(JSON)
    must_see_poi_ids: Mapped[list] = mapped_column(JSON, default=list)
    hotel_tier: Mapped[str] = mapped_column(String(20), default="any")
    preferences: Mapped[dict] = mapped_column(JSON)
    avoid_categories: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    avoid_poi_ids: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    max_ride_min: Mapped[int | None] = mapped_column(Integer)  # longest single ride; null = any length
    travellers: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")  # [{name, interests, avoid}]
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | confirmed | completed
    confirmed_plan_id: Mapped[int | None] = mapped_column(Integer)
    unavailable_modes: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    city: Mapped[City] = relationship()
    plans: Mapped[list["Plan"]] = relationship(back_populates="trip", cascade="all, delete-orphan", order_by="Plan.id")


class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id"), index=True)
    transport_mode: Mapped[str] = mapped_column(String(20))
    total_cost: Mapped[float] = mapped_column(Float, default=0)
    within_budget: Mapped[bool] = mapped_column(Boolean, default=True)
    fitness: Mapped[float] = mapped_column(Float, default=0)
    hotel_id: Mapped[int | None] = mapped_column(ForeignKey("hotels.id"))
    rooms: Mapped[int] = mapped_column(Integer, default=0)
    nights: Mapped[int] = mapped_column(Integer, default=0)
    edited: Mapped[bool] = mapped_column(Boolean, server_default=false(), default=False)  # changed by the traveller
    changes: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")  # replans during the trip: [{at, text}]
    skipped_poi_ids: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    outbound_option_id: Mapped[int] = mapped_column(ForeignKey("transport_options.id"))
    return_option_id: Mapped[int] = mapped_column(ForeignKey("transport_options.id"))

    trip: Mapped[Trip] = relationship(back_populates="plans")
    hotel: Mapped[Hotel | None] = relationship()
    outbound: Mapped[TransportOption] = relationship(foreign_keys=[outbound_option_id])
    inbound: Mapped[TransportOption] = relationship(foreign_keys=[return_option_id])
    items: Mapped[list["PlanItem"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", order_by="PlanItem.start, PlanItem.end, PlanItem.id")
    steps: Mapped[list["BookingStep"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan", order_by="BookingStep.id")


class PlanItem(Base):
    __tablename__ = "plan_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id"), index=True)
    day: Mapped[int] = mapped_column(Integer)  # 1 = first day in the city, 0 = travelling there before Day 1
    start: Mapped[datetime] = mapped_column(DateTime)
    end: Mapped[datetime] = mapped_column(DateTime)
    type: Mapped[str] = mapped_column(String(20))  # poi | transfer | rest | hotel | intercity
    label: Mapped[str] = mapped_column(String(200))
    detail: Mapped[str] = mapped_column(String(300), default="")
    poi_id: Mapped[int | None] = mapped_column(ForeignKey("pois.id"))
    cost: Mapped[float] = mapped_column(Float, default=0)
    is_estimate: Mapped[bool] = mapped_column(Boolean, default=False)
    is_lunch: Mapped[bool] = mapped_column(Boolean, default=False)

    plan: Mapped[Plan] = relationship(back_populates="items")
    poi: Mapped[POI | None] = relationship()


class BookingStep(Base):
    __tablename__ = "booking_steps"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # outbound | return | hotel
    label: Mapped[str] = mapped_column(String(200))
    vendor: Mapped[str] = mapped_column(String(80))
    deep_link: Mapped[str] = mapped_column(String(1000))
    prefilled: Mapped[bool] = mapped_column(Boolean, default=False)
    details: Mapped[list] = mapped_column(JSON, default=list)
    done: Mapped[bool] = mapped_column(Boolean, default=False)

    plan: Mapped[Plan] = relationship(back_populates="steps")


class Reminder(Base):
    __tablename__ = "reminders"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    trip_id: Mapped[int] = mapped_column(ForeignKey("trips.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # trip_tomorrow | check_in_today
    due_on: Mapped[date] = mapped_column(Date, index=True)
    expires_on: Mapped[date] = mapped_column(Date)
    message: Mapped[str] = mapped_column(String(300))
    dismissed: Mapped[bool] = mapped_column(Boolean, default=False)
    emailed_at: Mapped[datetime | None] = mapped_column(DateTime)


class Feedback(Base):
    """One answer sheet per person for the user study. Sending it again replaces it."""
    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    easy: Mapped[int] = mapped_column(Integer)
    interests: Mapped[int] = mapped_column(Integer)
    realistic: Mapped[int] = mapped_column(Integer)
    costs: Mapped[int] = mapped_column(Integer)
    reuse: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class ApiCache(Base):
    __tablename__ = "api_cache"
    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    provider: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
