import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def nth(year, month, weekday, n):
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def easter_sunday(year):
    """Anonymous Gregorian Computus algorithm for Easter Sunday."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def holidays(year):
    memorial = date(year, 5, 31)
    memorial -= timedelta(days=memorial.weekday())
    appreciation = nth(year, 9, 6, 2)
    thanksgiving = nth(year, 11, 3, 4)
    easter = easter_sunday(year)
    return [
        # Major holidays (full atmosphere + DOT tape shift)
        ("winter-run", "Winter Run", 28, date(year, 12, 25), 1, "#86d4ef"),
        ("thanksgiving", "Thanksgiving", 14, thanksgiving, 1, "#e89242"),
        ("veterans-day", "Veterans Day", 28, date(year, 11, 11), 1, "#c5c37f"),
        ("night-shift", "Night Shift", 28, date(year, 10, 31), 1, "#ff9954"),
        ("independence-day", "Independence Day", 28, date(year, 7, 4), 1, "#82a9ed"),
        ("memorial-day", "Memorial Day", 28, memorial, 1, "#e38c78"),
        ("easter", "Easter", 21, easter, 1, "#c7a6f5"),
        # Minor holidays (secondary trim + seasonal stamp + Seasonal Pick tab)
        ("new-year", "New Year", 14, date(year, 1, 1), 1, "#d8cba5"),
        ("mlk-day", "MLK Day", 10, nth(year, 1, 0, 3), 1, "#d4b572"),
        ("valentines-day", "Valentine’s Day", 9, date(year, 2, 14), 1, "#f27999"),
        ("presidents-day", "Presidents’ Day", 10, nth(year, 2, 0, 3), 1, "#8ab4f8"),
        ("st-patricks-day", "St. Patrick’s Day", 14, date(year, 3, 17), 1, "#8adc9d"),
        ("earth-day", "Earth Day", 10, date(year, 4, 22), 1, "#79d99b"),
        ("cinco-de-mayo", "Cinco de Mayo", 10, date(year, 5, 5), 1, "#ff8c5a"),
        ("mothers-day", "Mother’s Day", 12, nth(year, 5, 6, 2), 1, "#f5a6c8"),
        ("flag-day", "Flag Day", 10, date(year, 6, 14), 1, "#9bb8f5"),
        ("juneteenth", "Juneteenth", 10, date(year, 6, 19), 1, "#f2c14e"),
        ("fathers-day", "Father’s Day", 14, nth(year, 6, 6, 3), 1, "#cdb2ff"),
        ("graduation", "Graduation Season", 14, date(year, 6, 1), 12, "#e8c468"),
        ("summer-haul", "Summer Haul", 7, date(year, 7, 15), 25, "#ffb347"),
        ("back-to-school", "Back to School", 10, date(year, 8, 22), 14, "#f4c430"),
        ("labor-day", "Labor Day", 14, nth(year, 9, 0, 1), 1, "#ffcd78"),
        ("driver-appreciation", "Driver Appreciation Week", 14, appreciation, 7, "#f7bb66"),
    ]


def event_rows(year):
    major_slugs = {"winter-run", "thanksgiving", "veterans-day", "night-shift", "independence-day", "memorial-day", "easter", "summer-haul"}
    for slug, label, lead, day, duration, color in holidays(year):
        yield {"slug": slug, "label": label, "tier": "major" if slug in major_slugs else "minor",
               "start": (day - timedelta(days=lead)).isoformat(), "end": (day + timedelta(days=duration - 1)).isoformat(),
               "day": day.isoformat(), "color": color}


def active_events(day):
    today = day.isoformat()
    return sorted((row for year in (day.year - 1, day.year, day.year + 1) for row in event_rows(year)
                   if row["start"] <= today <= row["end"]),
                  key=lambda row: (row["day"] < today, row["day"]))


def current(day):
    return next(iter(active_events(day)), None)


def write_calendar():
    year = date.today().year
    rows = [row for y in range(year - 1, year + 4) for row in event_rows(y)]
    (ROOT / "public/merch/seasons.json").write_text(json.dumps(rows) + "\n")
