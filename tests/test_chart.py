from datetime import date, datetime, time, timedelta, timezone

from fastapi.testclient import TestClient

from app.chart import compute_chart, vimshottari_dashas
from app.main import app

HYDERABAD = {"latitude": 17.385, "longitude": 78.4867}


def planet(chart, name):
    return next(p for p in chart["planets"] if p["name"] == name)


def chart_for(day, clock):
    return compute_chart(day, clock, "Asia/Kolkata", **HYDERABAD)


def test_sun_enters_sidereal_aries_in_mid_april():
    # Mesha Sankranti 2024 (Sun entering sidereal Aries) fell on the evening
    # of 13 April in India, so by noon on the 14th the Sun is just inside Aries.
    sun = planet(chart_for(date(2024, 4, 14), time(12, 0)), "Sun")
    assert sun["sign"] == "Aries"
    assert sun["degree_in_sign"] < 2
    assert sun["nakshatra"] == "Ashwini"


def test_sun_still_in_pisces_the_day_before():
    sun = planet(chart_for(date(2024, 4, 13), time(6, 0)), "Sun")
    assert sun["sign"] == "Pisces"


def test_matches_published_chart_for_india_independence():
    # A widely published reference chart: 15 Aug 1947, 00:00, New Delhi.
    # Taurus rising, Moon in Cancer in Pushya, Saturn period running until 1965.
    chart = compute_chart(date(1947, 8, 15), time(0, 0), "Asia/Kolkata", 28.6139, 77.2090)
    assert chart["ascendant"]["sign"] == "Taurus"
    assert abs(chart["ascendant"]["degree_in_sign"] - 7.75) < 0.2
    moon = planet(chart, "Moon")
    assert (moon["sign"], moon["nakshatra"], moon["house"]) == ("Cancer", "Pushya", 3)
    assert planet(chart, "Jupiter")["sign"] == "Libra"
    assert planet(chart, "Rahu")["sign"] == "Taurus"
    first, second = chart["dashas"][0], chart["dashas"][1]
    assert first["lord"] == "Saturn"
    assert (second["lord"], second["start"].year) == ("Mercury", 1965)


def test_ketu_is_opposite_rahu():
    chart = chart_for(date(1995, 8, 15), time(14, 30))
    rahu, ketu = planet(chart, "Rahu"), planet(chart, "Ketu")
    assert abs((ketu["longitude"] - rahu["longitude"]) % 360 - 180) < 1e-3
    assert (ketu["house"] - rahu["house"]) % 12 == 6


def test_ascendant_is_near_the_sun_at_sunrise():
    # At sunrise the Sun sits on the eastern horizon, which is the ascendant.
    chart = chart_for(date(2024, 4, 14), time(6, 0))
    gap = abs(chart["ascendant"]["longitude"] - planet(chart, "Sun")["longitude"])
    assert min(gap, 360 - gap) < 8


def test_ascendant_is_house_one_and_all_grahas_present():
    chart = chart_for(date(1995, 8, 15), time(14, 30))
    assert chart["ascendant"]["house"] == 1
    names = [p["name"] for p in chart["planets"]]
    assert names == [
        "Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn",
        "Rahu", "Ketu",
    ]
    assert all(1 <= p["house"] <= 12 and 1 <= p["pada"] <= 4 for p in chart["planets"])


def test_dashas_span_120_years_without_gaps():
    birth = datetime(1995, 8, 15, 9, 0, tzinfo=timezone.utc)
    periods = vimshottari_dashas(moon_longitude=100.0, birth_utc=birth)
    assert len(periods) == 9
    for earlier, later in zip(periods, periods[1:]):
        assert earlier.end == later.start
    total_days = (periods[-1].end - periods[0].start).days
    assert abs(total_days - 120 * 365.25) <= 1
    # The period running at birth must contain the birth date.
    assert periods[0].start <= birth.date() < periods[0].end


def test_dasha_starts_with_the_moon_nakshatra_lord():
    birth = datetime(2000, 1, 1, tzinfo=timezone.utc)
    # 0 degrees is the very start of Ashwini (lord Ketu, 7 years): nothing used up.
    periods = vimshottari_dashas(0.0, birth)
    assert periods[0].lord == "Ketu"
    assert periods[0].start == birth.date()
    assert periods[1].lord == "Venus"
    # Halfway through Bharani (lord Venus, 20 years): 10 years already elapsed.
    half_bharani = 360 / 27 * 1.5
    periods = vimshottari_dashas(half_bharani, birth)
    assert periods[0].lord == "Venus"
    assert abs((birth.date() - periods[0].start) - timedelta(days=3652.5)) <= timedelta(days=1)


def test_chart_endpoint():
    client = TestClient(app)
    response = client.post(
        "/chart",
        json={
            "birth_date": "1995-08-15",
            "birth_time": "14:30",
            "timezone": "Asia/Kolkata",
            **HYDERABAD,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["birth_utc"].startswith("1995-08-15T09:00")
    assert len(body["planets"]) == 9
    assert body["current_dasha"] is not None


def test_chart_endpoint_rejects_bad_input():
    client = TestClient(app)
    base = {"birth_date": "1995-08-15", "birth_time": "14:30", **HYDERABAD}
    assert client.post("/chart", json={**base, "timezone": "Mars/Olympus"}).status_code == 422
    assert client.post(
        "/chart", json={**base, "timezone": "Asia/Kolkata", "latitude": 120}
    ).status_code == 422


def test_navamsa_sign_follows_the_standard_rule():
    from app.chart import SIGNS, navamsa_sign_index

    # The first navamsa of each element's signs starts from a fixed sign:
    # fire from Aries, earth from Capricorn, air from Libra, water from Cancer.
    assert SIGNS[navamsa_sign_index(0)] == "Aries"
    assert SIGNS[navamsa_sign_index(30)] == "Capricorn"
    assert SIGNS[navamsa_sign_index(60)] == "Libra"
    assert SIGNS[navamsa_sign_index(90)] == "Cancer"
    # 3 degrees 20 minutes into Aries the second navamsa, Taurus, begins.
    assert SIGNS[navamsa_sign_index(3.34)] == "Taurus"
    assert SIGNS[navamsa_sign_index(359.9)] == "Pisces"


def test_every_point_has_a_navamsa_placement():
    chart = compute_chart(date(1995, 8, 15), time(14, 30), "Asia/Kolkata", 17.385, 78.4867)
    assert chart["ascendant"]["navamsa_house"] == 1
    for planet in chart["planets"]:
        assert planet["navamsa_sign"]
        assert 1 <= planet["navamsa_house"] <= 12
    rahu = next(p for p in chart["planets"] if p["name"] == "Rahu")
    ketu = next(p for p in chart["planets"] if p["name"] == "Ketu")
    # Opposite points stay opposite on the navamsa chart.
    assert (ketu["navamsa_house"] - rahu["navamsa_house"]) % 12 == 6


def test_antardashas_fill_each_major_period_exactly():
    chart = compute_chart(date(1995, 8, 15), time(14, 30), "Asia/Kolkata", 17.385, 78.4867)
    for dasha in chart["dashas"]:
        subs = dasha["antardashas"]
        assert len(subs) == 9
        assert subs[0]["lord"] == dasha["lord"]
        assert subs[0]["start"] == dasha["start"]
        assert abs((subs[-1]["end"] - dasha["end"]).days) <= 1
        for earlier, later in zip(subs, subs[1:]):
            assert earlier["end"] == later["start"]


def test_antardasha_lengths_are_proportional():
    chart = compute_chart(date(1995, 8, 15), time(14, 30), "Asia/Kolkata", 17.385, 78.4867)
    venus = next(d for d in chart["dashas"] if d["lord"] == "Venus")
    first = venus["antardashas"][0]
    # Venus in Venus lasts 20 * 20 / 120 years = 3 years 4 months.
    assert abs((first["end"] - first["start"]).days - 1217) <= 2


def test_current_antardasha_is_inside_the_current_dasha():
    chart = compute_chart(date(1995, 8, 15), time(14, 30), "Asia/Kolkata", 17.385, 78.4867)
    current, sub = chart["current_dasha"], chart["current_antardasha"]
    assert current["start"] <= sub["start"] and sub["end"] <= current["end"]
