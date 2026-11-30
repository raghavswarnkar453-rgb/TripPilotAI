"""Booking assistance: ESTIMATED options plus deep links to real booking sites. Nothing is booked here.
Mirrored by frontend/src/lib/trip-schema.ts."""
from typing import Literal

from pydantic import BaseModel, Field


class BookingLink(BaseModel):
    provider: str
    label: str
    url: str


class TransportOption(BaseModel):
    mode: Literal["flight", "train", "bus", "car"]
    title: str
    duration_hours: float
    price_unit: str  # e.g. "per person, one way" or "per vehicle, round trip"
    price_min: int
    price_max: int
    group_round_trip_min: int  # whole group, return journey
    group_round_trip_max: int
    fits_budget: bool
    recommended: bool = False
    why: str = ""
    note: str = ""
    links: list[BookingLink] = Field(default_factory=list)


class StayOption(BaseModel):
    tier: Literal["budget", "midrange", "premium"]
    title: str
    description: str
    nightly_min: int  # per room
    nightly_max: int
    total_min: int  # all rooms, all nights
    total_max: int
    fits_budget: bool
    recommended: bool = False
    links: list[BookingLink] = Field(default_factory=list)


class BookingsInfo(BaseModel):
    origin: str | None = None
    distance_km: int | None = None  # straight-line
    road_km_estimate: int | None = None
    nights: int = 0
    rooms: int = 1
    transport: list[TransportOption] = Field(default_factory=list)
    stays: list[StayOption] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Estimates only - not live fares or availability, and nothing is booked here. "
        "Use the links to see real prices on the provider's site."
    )
