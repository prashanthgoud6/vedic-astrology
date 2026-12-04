"""Vedic (sidereal) birth chart calculation.

Positions come from the Swiss Ephemeris. Everything here uses the Lahiri
ayanamsa and whole-sign houses, the most common choices in Indian astrology.
"""

from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import swisseph as swe

SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]

NAKSHATRAS = [
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
    "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha",
    "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana",
    "Dhanishta", "Shatabhisha", "Purva Bhadrapada", "Uttara Bhadrapada",
    "Revati",
]

# Vimshottari dasha: the nine lords in order, with their period in years.
# The 27 nakshatras cycle through these lords three times, starting at Ashwini.
DASHA_ORDER = [
    ("Ketu", 7), ("Venus", 20), ("Sun", 6), ("Moon", 10), ("Mars", 7),
    ("Rahu", 18), ("Jupiter", 16), ("Saturn", 19), ("Mercury", 17),
]

GRAHAS = {
    "Sun": swe.SUN,
    "Moon": swe.MOON,
    "Mars": swe.MARS,
    "Mercury": swe.MERCURY,
    "Jupiter": swe.JUPITER,
    "Venus": swe.VENUS,
    "Saturn": swe.SATURN,
    "Rahu": swe.MEAN_NODE,
}

NAKSHATRA_SPAN = 360 / 27  # 13 degrees 20 minutes
DASHA_CYCLE_YEARS = 120
PADA_SPAN = NAKSHATRA_SPAN / 4
DAYS_PER_YEAR = 365.25

# Moshier is the ephemeris built into the library, so no data files are needed.
CALC_FLAGS = swe.FLG_MOSEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED


@dataclass
class Placement:
    name: str
    longitude: float  # sidereal, 0-360
    sign: str
    degree_in_sign: float
    nakshatra: str
    pada: int
    house: int
    retrograde: bool
    # Navamsa (D9) chart: the sign this point falls in, and its house there.
    navamsa_sign: str = ""
    navamsa_house: int = 0


@dataclass
class SubPeriod:
    lord: str
    start: date
    end: date


@dataclass
class DashaPeriod:
    lord: str
    start: date
    end: date
    # The nine sub-periods (antardashas) inside this major period.
    antardashas: list[SubPeriod]


def to_utc(birth_date: date, birth_time: time, tz_name: str) -> datetime:
    local = datetime.combine(birth_date, birth_time, tzinfo=ZoneInfo(tz_name))
    return local.astimezone(timezone.utc)


def julian_day(moment_utc: datetime) -> float:
    hours = (
        moment_utc.hour
        + moment_utc.minute / 60
        + moment_utc.second / 3600
    )
    return swe.julday(moment_utc.year, moment_utc.month, moment_utc.day, hours)


def navamsa_sign_index(longitude: float) -> int:
    """Which sign a longitude falls in on the navamsa (D9) chart.

    The zodiac is cut into 108 navamsas of 3 degrees 20 minutes. Counting
    them from 0 degrees Aries, they run through the twelve signs in order,
    nine times over.
    """
    # Multiplying by 3/10 instead of dividing by 3.333... keeps exact sign
    # boundaries (30, 60, ...) from landing just below a whole number.
    return int((longitude % 360) * 3 / 10 + 1e-9) % 12


def antardashas(lord_index: int, start: datetime, years: int) -> list[SubPeriod]:
    """Split one major period into its nine sub-periods.

    They start with the major lord itself and follow the usual order. Each
    one's share of the period equals its lord's share of the 120-year cycle.
    """
    subs = []
    for step in range(9):
        sub_lord, sub_years = DASHA_ORDER[(lord_index + step) % 9]
        length = timedelta(days=years * sub_years / DASHA_CYCLE_YEARS * DAYS_PER_YEAR)
        subs.append(SubPeriod(lord=sub_lord, start=start.date(), end=(start + length).date()))
        start += length
    return subs


def describe(name: str, longitude: float, asc_sign: int, retrograde: bool) -> Placement:
    longitude %= 360
    sign_index = int(longitude // 30)
    nak_index = int(longitude // NAKSHATRA_SPAN)
    pada = int((longitude % NAKSHATRA_SPAN) // PADA_SPAN) + 1
    return Placement(
        name=name,
        longitude=round(longitude, 4),
        sign=SIGNS[sign_index],
        degree_in_sign=round(longitude % 30, 4),
        nakshatra=NAKSHATRAS[nak_index],
        pada=pada,
        # Whole-sign houses: the ascendant's sign is house 1, the next is 2, ...
        house=(sign_index - asc_sign) % 12 + 1,
        retrograde=retrograde,
    )


def vimshottari_dashas(moon_longitude: float, birth_utc: datetime) -> list[DashaPeriod]:
    """The nine major periods, starting from the one running at birth.

    The Moon's nakshatra picks the first lord. How far the Moon has already
    travelled through that nakshatra is how much of that period was used up
    before birth.
    """
    moon_longitude %= 360
    nak_index = int(moon_longitude // NAKSHATRA_SPAN)
    elapsed_fraction = (moon_longitude % NAKSHATRA_SPAN) / NAKSHATRA_SPAN
    first = nak_index % 9

    periods = []
    lord, years = DASHA_ORDER[first]
    start = birth_utc - timedelta(days=elapsed_fraction * years * DAYS_PER_YEAR)
    for step in range(9):
        index = (first + step) % 9
        lord, years = DASHA_ORDER[index]
        end = start + timedelta(days=years * DAYS_PER_YEAR)
        periods.append(
            DashaPeriod(
                lord=lord,
                start=start.date(),
                end=end.date(),
                antardashas=antardashas(index, start, years),
            )
        )
        start = end
    return periods


def compute_chart(
    birth_date: date,
    birth_time: time,
    tz_name: str,
    latitude: float,
    longitude: float,
) -> dict:
    birth_utc = to_utc(birth_date, birth_time, tz_name)
    jd = julian_day(birth_utc)
    swe.set_sid_mode(swe.SIDM_LAHIRI)

    _cusps, angles = swe.houses_ex(jd, latitude, longitude, b"W", swe.FLG_SIDEREAL)
    asc_longitude = angles[0] % 360
    asc_sign = int(asc_longitude // 30)

    placements = []
    for name, body in GRAHAS.items():
        position, _ = swe.calc_ut(jd, body, CALC_FLAGS)
        lon, speed = position[0], position[3]
        # The nodes always move backwards, so "retrograde" is not meaningful
        # for them; the Sun and Moon never are.
        retro = speed < 0 and name not in ("Sun", "Moon", "Rahu")
        placements.append(describe(name, lon, asc_sign, retro))
        if name == "Rahu":
            # Ketu is always exactly opposite Rahu.
            placements.append(describe("Ketu", lon + 180, asc_sign, False))

    ascendant = describe("Ascendant", asc_longitude, asc_sign, False)
    # Navamsa houses are counted from the ascendant's navamsa sign.
    navamsa_asc = navamsa_sign_index(ascendant.longitude)
    for point in [ascendant, *placements]:
        index = navamsa_sign_index(point.longitude)
        point.navamsa_sign = SIGNS[index]
        point.navamsa_house = (index - navamsa_asc) % 12 + 1

    moon = next(p for p in placements if p.name == "Moon")
    dashas = vimshottari_dashas(moon.longitude, birth_utc)
    today = datetime.now(timezone.utc).date()
    current = next((d for d in dashas if d.start <= today < d.end), None)
    current_sub = None
    if current:
        current_sub = next((s for s in current.antardashas if s.start <= today < s.end), None)

    return {
        "birth_utc": birth_utc.isoformat(),
        "ayanamsa": "Lahiri",
        "ascendant": asdict(ascendant),
        "planets": [asdict(p) for p in placements],
        "dashas": [asdict(d) for d in dashas],
        "current_dasha": asdict(current) if current else None,
        "current_antardasha": asdict(current_sub) if current_sub else None,
    }
