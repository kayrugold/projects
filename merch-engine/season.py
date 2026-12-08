import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def nth(year, month, weekday, n):
    first = date(year, month, 1)
    return first + timedelta(days=(weekday - first.weekday()) % 7 + 7 * (n - 1))


def holidays(year):
    memorial = date(year, 5, 31)
    memorial -= timedelta(days=memorial.weekday())
    appreciation = nth(year, 9, 6, 2)
    return [
        ("winter-run", "Winter Run", 28, date(year, 12, 25), 1, "#86d4ef"),
        ("independence-day", "Independence Day", 28, date(year, 7, 4), 1, "#82a9ed"),
        ("night-shift", "Night Shift", 28, date(year, 10, 31), 1, "#ff9954"),
        ("memorial-day", "Memorial Day", 28, memorial, 1, "#e38c78"),
        ("veterans-day", "Veterans Day", 28, date(year, 11, 11), 1, "#c5c37f"),
        ("new-year", "New Year", 14, date(year, 1, 1), 1, "#d8cba5"),
        ("st-patricks-day", "St. Patrick’s Day", 14, date(year, 3, 17), 1, "#8adc9d"),
        ("fathers-day", "Father’s Day", 14, nth(year, 6, 6, 3), 1, "#cdb2ff"),
        ("labor-day", "Labor Day", 14, nth(year, 9, 0, 1), 1, "#ffcd78"),
        ("driver-appreciation", "Driver Appreciation Week", 14, appreciation, 7, "#f7bb66"),
    ]


def event_rows(year):
    for slug, label, lead, day, duration, color in holidays(year):
        yield {"slug": slug, "label": label, "tier": "major" if lead == 28 else "minor",
               "start": (day - timedelta(days=lead)).isoformat(), "end": (day + timedelta(days=duration - 1)).isoformat(),
               "day": day.isoformat(), "color": color}


def current(day):
    active = [row for year in (day.year, day.year + 1) for row in event_rows(year)
              if row["start"] <= day.isoformat() <= row["end"]]
    return min(active, key=lambda row: (row["day"] < day.isoformat(), row["day"]), default=None)


def write_calendar():
    year = date.today().year
    rows = [row for y in range(year - 1, year + 4) for row in event_rows(y)]
    (ROOT / "public/merch/seasons.json").write_text(json.dumps(rows) + "\n")
