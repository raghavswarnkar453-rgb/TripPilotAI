import datetime as dt

from app.schemas.trip import DestinationInfo, TripRequest
from app.services.bookings import build_bookings, haversine_km

START = dt.date.today() + dt.timedelta(days=5)


def req(origin="Jaipur", days=4, travelers=2, budget=30000, dest="Manali, Himachal Pradesh"):
    return TripRequest(destination=dest, origin=origin, start_date=START,
                       end_date=START + dt.timedelta(days=days - 1), budget=budget, travelers=travelers)


MANALI = DestinationInfo(query="Manali", display_name="Manali, Kullu, Himachal Pradesh, India", latitude=32.2454, longitude=77.1873)
JAIPUR = DestinationInfo(query="Jaipur", display_name="Jaipur, Rajasthan, India", latitude=26.9124, longitude=75.7873)
DELHI = DestinationInfo(query="Delhi", display_name="Delhi, India", latitude=28.6139, longitude=77.2090)
MUMBAI = DestinationInfo(query="Mumbai", display_name="Mumbai, Maharashtra, India", latitude=19.0760, longitude=72.8777)
SHIMLA = DestinationInfo(query="Shimla", display_name="Shimla, Himachal Pradesh, India", latitude=31.1048, longitude=77.1734)
CHANDIGARH = DestinationInfo(query="Chandigarh", display_name="Chandigarh, India", latitude=30.7333, longitude=76.7794)


def modes(b):
    return [o.mode for o in b.transport]


def test_haversine_matches_known_distance():
    assert 1130 < haversine_km(DELHI.latitude, DELHI.longitude, MUMBAI.latitude, MUMBAI.longitude) < 1170


def test_medium_distance_offers_flight_train_bus_and_car_and_recommends_one():
    b = build_bookings(req(), MANALI, JAIPUR)
    assert set(modes(b)) >= {"flight", "train", "bus", "car"}
    assert sum(o.recommended for o in b.transport) == 1
    assert b.distance_km and 550 < b.distance_km < 700


def test_short_distance_has_no_flight_and_recommends_car_for_a_group():
    b = build_bookings(req(origin="Chandigarh"), MANALI, CHANDIGARH)
    assert "flight" not in modes(b)
    assert next(o for o in b.transport if o.recommended).mode == "car"


def test_long_distance_has_no_car_and_recommends_flight():
    b = build_bookings(req(origin="Mumbai", budget=80000), MANALI, MUMBAI)
    assert "car" not in modes(b)
    assert next(o for o in b.transport if o.recommended).mode == "flight"


def test_price_ranges_are_ordered_and_group_totals_scale_with_travellers():
    two = build_bookings(req(travelers=2), MANALI, DELHI)
    four = build_bookings(req(travelers=4), MANALI, DELHI)
    for o in two.transport:
        assert 0 < o.price_min < o.price_max
        assert o.group_round_trip_min <= o.group_round_trip_max
    t2 = next(o for o in two.transport if o.mode == "train")
    t4 = next(o for o in four.transport if o.mode == "train")
    assert t4.group_round_trip_min == 2 * t2.group_round_trip_min


def test_every_option_links_to_a_real_site_with_the_search_prefilled():
    b = build_bookings(req(), MANALI, JAIPUR)
    flight = next(o for o in b.transport if o.mode == "flight")
    assert flight.links[0].url.startswith("https://www.google.com/travel/flights?q=")
    assert "Jaipur" in flight.links[0].url and "Manali" in flight.links[0].url
    car = next(o for o in b.transport if o.mode == "car")
    assert "origin=Jaipur" in car.links[0].url
    for o in b.transport:
        assert o.links and all(l.url.startswith("https://") for l in o.links)
    booking = b.stays[0].links[0].url
    assert booking.startswith("https://www.booking.com/") and f"checkin={START.isoformat()}" in booking
    assert "group_adults=2" in booking and "no_rooms=1" in booking


def test_stays_cover_three_tiers_and_math_uses_nights_and_rooms():
    b = build_bookings(req(days=4, travelers=3), MANALI, JAIPUR)  # 3 nights, 2 rooms
    assert [s.tier for s in b.stays] == ["budget", "midrange", "premium"]
    assert (b.nights, b.rooms) == (3, 2)
    budget = b.stays[0]
    assert budget.total_min == budget.nightly_min * 3 * 2 and budget.total_max == budget.nightly_max * 3 * 2
    assert sum(s.recommended for s in b.stays) == 1


def test_small_budget_recommends_budget_tier_and_marks_premium_as_not_fitting():
    b = build_bookings(req(budget=12000), MANALI, JAIPUR)
    assert next(s for s in b.stays if s.recommended).tier == "budget"
    assert b.stays[-1].fits_budget is False


def test_day_trip_has_no_stays():
    b = build_bookings(req(days=1), MANALI, JAIPUR)
    assert b.stays == [] and any("Day trip" in n for n in b.notes)


def test_no_origin_means_no_transport_but_a_helpful_note_and_stays_still_work():
    b = build_bookings(req(origin=None), MANALI, None)
    assert b.transport == [] and b.stays
    assert any("Travelling from" in n for n in b.notes)


def test_unresolved_origin_is_explained_not_guessed():
    b = build_bookings(req(origin="Qwertyland"), MANALI, None)
    assert b.transport == [] and any("couldn't locate" in n for n in b.notes)


def test_nearby_origin_only_suggests_local_transport():
    b = build_bookings(req(origin="Shimla"), SHIMLA, SHIMLA)
    assert b.transport == [] and any("very close" in n for n in b.notes)


def _run_planner(monkeypatch, origin_name, origin_fails=False):
    import asyncio

    from app.core.config import Settings
    from app.schemas.trip import WeatherInfo
    from app.services import gemini, planner
    from app.services.errors import DestinationNotFound
    from app.services.llm import LLMResult, Provider
    from tests.test_planner import plan_json

    async def fake_geocode(client, query, ua):
        if query == "Manali, Himachal Pradesh":
            return MANALI
        if origin_fails:
            raise DestinationNotFound("nope")
        return JAIPUR

    async def fake_weather(*a, **k):
        return WeatherInfo(status="unavailable")

    async def fake_places(*a, **k):
        return [], "unavailable"

    async def fake_plan(client, settings, r, dest, weather, attractions):
        return LLMResult(gemini.parse_plan(plan_json(), r.num_days), Provider("groq", "k", "m"), [])

    monkeypatch.setattr(planner, "geocode", fake_geocode)
    monkeypatch.setattr(planner, "fetch_weather", fake_weather)
    monkeypatch.setattr(planner, "fetch_attractions", fake_places)
    monkeypatch.setattr(planner, "generate_plan", fake_plan)
    planner._geo_cache = planner.TTLCache(60)  # isolate from other tests
    r = req(origin=origin_name, days=2)
    return asyncio.run(planner.generate_trip(r, Settings(groq_api_key="k", groq_model="m", llm_provider="groq")))


def test_planner_returns_bookings_with_transport_for_a_known_origin(monkeypatch):
    res = _run_planner(monkeypatch, "Jaipur")
    assert res.bookings is not None and res.bookings.transport and res.bookings.stays


def test_planner_still_succeeds_when_the_origin_cannot_be_found(monkeypatch):
    res = _run_planner(monkeypatch, "Qwertyland", origin_fails=True)
    assert res.itinerary.days and res.bookings.transport == []
    assert any("couldn't locate" in n for n in res.bookings.notes)
