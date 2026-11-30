"""Booking assistance without fake data.

Transport and stay options are rule-of-thumb ESTIMATES computed from real distance and the user's trip
(labelled as estimates everywhere), and every option links to a real booking site with the search pre-filled.
No fare, seat, room or availability is ever invented.
"""
import math
from urllib.parse import quote, quote_plus

from app.schemas.bookings import BookingLink, BookingsInfo, StayOption, TransportOption
from app.schemas.trip import DestinationInfo, TripRequest

CIRCUITY = 1.3  # road/rail distance is longer than the straight line
CAR_SEATS = 4
TRANSPORT_BUDGET_SHARE = 0.35  # an option "fits" if its cheapest group fare is within this share of the budget
STAY_BUDGET_SHARE = 0.45

# nightly price range per room in INR (rough Indian market ranges)
STAY_TIERS = {
    "budget": (800, 1800, "Budget stay", "Hostel, homestay or simple guesthouse. Basic room, good for short stays."),
    "midrange": (2000, 4500, "Mid-range hotel", "Comfortable 3-star style hotel with breakfast options and good locations."),
    "premium": (5500, 12000, "Premium hotel / resort", "4-5 star hotel or resort with extra comfort, views and facilities."),
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _r(n: float, step: int = 50) -> int:
    return int(round(n / step) * step)


def _short(text: str) -> str:
    return text.split(",")[0].strip()


def _link(provider: str, label: str, url: str) -> BookingLink:
    return BookingLink(provider=provider, label=label, url=url)


def transport_links(mode: str, origin: str, dest: str, start: str, end: str) -> list[BookingLink]:
    o, d = quote(origin), quote(dest)
    if mode == "flight":
        q = quote_plus(f"Flights from {origin} to {dest} on {start} returning {end}")
        return [
            _link("Google Flights", "Search flights", f"https://www.google.com/travel/flights?q={q}"),
            _link("MakeMyTrip", "MakeMyTrip flights", "https://www.makemytrip.com/flights/"),
        ]
    if mode == "train":
        q = quote_plus(f"trains from {origin} to {dest}")
        return [
            _link("IRCTC", "IRCTC (official)", "https://www.irctc.co.in/nget/train-search"),
            _link("ixigo", "ixigo trains", "https://www.ixigo.com/trains"),
            _link("Google", "Find trains", f"https://www.google.com/search?q={q}"),
        ]
    if mode == "bus":
        q = quote_plus(f"bus from {origin} to {dest}")
        return [
            _link("redBus", "redBus", "https://www.redbus.in/"),
            _link("Google", "Find buses", f"https://www.google.com/search?q={q}"),
        ]
    return [
        _link("Google Maps", "Route and distance", f"https://www.google.com/maps/dir/?api=1&origin={o}&destination={d}&travelmode=driving"),
        _link("Google", "Find cabs", f"https://www.google.com/search?q={quote_plus(f'outstation cab {origin} to {dest}')}"),
    ]


def stay_links(dest: str, start: str, end: str, guests: int, rooms: int) -> list[BookingLink]:
    return [
        _link("Booking.com", "Booking.com", f"https://www.booking.com/searchresults.html?ss={quote_plus(dest)}&checkin={start}&checkout={end}&group_adults={guests}&no_rooms={rooms}"),
        _link("Google Hotels", "Google Hotels", f"https://www.google.com/travel/search?q={quote_plus(f'hotels in {dest}')}"),
        _link("Airbnb", "Airbnb", f"https://www.airbnb.co.in/s/{quote(dest)}/homes?checkin={start}&checkout={end}&adults={guests}"),
    ]


def transport_options(
    req: TripRequest, origin_query: str, km_air: float, km_road: float
) -> list[TransportOption]:
    n = req.travelers
    start, end = req.start_date.isoformat(), req.end_date.isoformat()
    opts: list[TransportOption] = []

    def person_option(mode, title, hours, lo, hi, note) -> TransportOption:
        lo, hi = _r(lo), _r(max(hi, lo + 100))
        gmin, gmax = lo * n * 2, hi * n * 2
        return TransportOption(
            mode=mode, title=title, duration_hours=round(hours, 1), price_unit="per person, one way",
            price_min=lo, price_max=hi, group_round_trip_min=gmin, group_round_trip_max=gmax,
            fits_budget=gmin <= TRANSPORT_BUDGET_SHARE * req.budget, note=note,
            links=transport_links(mode, origin_query, req.destination, start, end),
        )

    if km_air >= 300:
        base = 2500 + 4.0 * km_air
        opts.append(person_option(
            "flight", "Flight", 3.5 + km_air / 700, min(max(base * 0.8, 2500), 18000), min(base * 1.7, 30000),
            "Door-to-door time includes airport buffers. Check the nearest airport and the road transfer from it.",
        ))
    if km_road >= 120:
        opts.append(person_option(
            "train", "Train (Sleeper to AC classes)", 1 + km_road / 55, max(150, 0.5 * km_road), max(450, 2.4 * km_road),
            "Some hill and remote destinations have no direct railway station. Check the nearest station and onward transport.",
        ))
    if 40 <= km_road <= 1600:
        opts.append(person_option(
            "bus", "Bus (Ordinary to AC sleeper)", 0.5 + km_road / 42, max(80, 1.1 * km_road), max(250, 2.6 * km_road),
            "Overnight sleeper buses run on many routes. Check operator ratings and boarding points.",
        ))
    if km_road <= 1300:
        vehicles = math.ceil(n / CAR_SEATS)
        lo, hi = _r(km_road * 2 * 11), _r(km_road * 2 * 17)
        gmin, gmax = lo * vehicles, hi * vehicles
        opts.append(TransportOption(
            mode="car", title=f"Cab / self-drive ({vehicles} vehicle{'s' if vehicles > 1 else ''})",
            duration_hours=round(0.5 + km_road / 48, 1), price_unit="per vehicle, round trip",
            price_min=lo, price_max=hi, group_round_trip_min=gmin, group_round_trip_max=gmax,
            fits_budget=gmin <= TRANSPORT_BUDGET_SHARE * req.budget,
            note="Rough fuel, toll and driver estimate. One-way drop taxis are often cheaper than a round trip.",
            links=transport_links("car", origin_query, req.destination, start, end),
        ))

    # Recommendation by distance, using the first available mode in the preferred order.
    if km_road < 250:
        order = ["car", "bus", "train"] if n >= 2 else ["bus", "car", "train"]
    elif km_road < 800:
        order = ["train", "bus", "flight"]
    else:
        order = ["flight", "train", "bus"]
    why = {"car": "Short trip: a shared cab is simple and flexible.", "bus": "Good value for this distance.",
           "train": "Comfortable and good value for this distance.", "flight": "Saves the most time on a long journey."}
    for mode in order:
        pick = next((o for o in opts if o.mode == mode), None)
        if pick:
            pick.recommended, pick.why = True, why[mode]
            break
    return opts


def stay_options(req: TripRequest, nights: int, rooms: int) -> list[StayOption]:
    if nights < 1:
        return []
    start, end = req.start_date.isoformat(), req.end_date.isoformat()
    links = stay_links(req.destination, start, end, req.travelers, rooms)
    out: list[StayOption] = []
    for tier, (lo, hi, title, desc) in STAY_TIERS.items():
        tmin, tmax = lo * nights * rooms, hi * nights * rooms
        out.append(StayOption(
            tier=tier, title=title, description=desc, nightly_min=lo, nightly_max=hi,
            total_min=tmin, total_max=tmax, fits_budget=tmin <= STAY_BUDGET_SHARE * req.budget, links=links,
        ))
    # Recommend the best tier whose typical cost stays within the stay share of the budget.
    pick = next((s for s in reversed(out) if (s.total_min + s.total_max) / 2 <= STAY_BUDGET_SHARE * req.budget), out[0])
    pick.recommended = True
    return out


def build_bookings(req: TripRequest, dest: DestinationInfo, origin: DestinationInfo | None) -> BookingsInfo:
    nights = max(0, (req.end_date - req.start_date).days)
    rooms = math.ceil(req.travelers / 2)
    info = BookingsInfo(origin=req.origin or None, nights=nights, rooms=rooms, stays=stay_options(req, nights, rooms))

    if not req.origin:
        info.notes.append("Add 'Travelling from' to see transport options for your journey.")
    elif origin is None:
        info.notes.append(f"We couldn't locate '{req.origin}', so transport options aren't shown. Check the spelling or add the state.")
    else:
        km_air = haversine_km(origin.latitude, origin.longitude, dest.latitude, dest.longitude)
        km_road = km_air * CIRCUITY
        info.distance_km, info.road_km_estimate = round(km_air), round(km_road)
        if km_air < 25:
            info.notes.append("Your origin and destination are very close: a local taxi or bus is all you need.")
        else:
            info.transport = transport_options(req, req.origin, km_air, km_road)
        if origin.ambiguous:
            info.notes.append(f"Several places are called '{_short(req.origin)}'. We assumed {origin.display_name}.")
    if nights < 1:
        info.notes.append("Day trip: no overnight stay needed.")
    return info
