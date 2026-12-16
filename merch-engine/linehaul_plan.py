"""Linehaul assortment and deterministic creative candidate selection."""

from collections import Counter
from datetime import date
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import random
import re

from linehaul_batch import EVERYDAY, WINTER, CHRISTMAS
from season import active_events, event_rows

TARGETS = {
    "work-tees": 10, "pocket-tees": 2, "long-sleeves": 3, "hoodies": 3,
    "hats": 3, "beanies": 2, "stickers": 2,
}
CAP_CONCEPTS = (
    ("cap-crest", "LINEHAUL / FREIGHT CO.", "workwear"),
    ("cap-tractor", "NIGHT FREIGHT", "night"),
    ("cap-shop", "SHOP / CREW", "workwear"),
)
MODE_TARGETS = {"native": 8, "hybrid": 12, "premium": 5}
PROFILES = {
    "work-tees": {"canvas": (4400, 5100), "placement": "chest"},
    "pocket-tees": {"canvas": (1500, 900), "placement": "pocket-safe"},
    "long-sleeves": {"canvas": (4100, 4800), "placement": "chest"},
    "hoodies": {"canvas": (4400, 4100), "placement": "chest"},
    "hats": {"canvas": (1600, 560), "placement": "embroidery"},
    "beanies": {"canvas": (1600, 680), "placement": "embroidery"},
    "stickers": {"canvas": (1900, 1900), "placement": "sticker"},
}
GARMENTS = {"black": "#15171a", "navy": "#232b43", "charcoal": "#37383c",
            "white": "#f6f3ed", "natural": "#e8d5b8"}
TOPICS = {
    "truck": "trucking", "diesel": "diesel", "coffee": "coffee", "tools": "workwear",
    "road": "highway", "snow": "winter", "tree": "christmas",
}
EXTRA = {
    "everyday": [
        ("reefer", "COLD CHAIN / NIGHT SHIFT"), ("reefer", "KEEP IT FROZEN / KEEP IT MOVING"),
        ("doubles", "TWO TRAILERS / ONE PAYLOAD"), ("doubles", "DUBS IN TOW / WESTBOUND"),
        ("cb", "CHANNEL 19 / ROAD CREW"), ("cb", "CLEAR ON THE LEFT / COME ON BACK"),
        ("night", "MIDNIGHT / LINEHAUL"), ("night", "THIRD SHIFT / FIRST LIGHT"),
        ("mountain", "GRADES AND GEARS / WESTBOUND"), ("mountain", "LOW GEAR / HIGH COUNTRY"),
        ("workwear", "CLOCK IN / PULL OUT"), ("workwear", "MILES ON THE CLOCK"),
        ("humor", "ASK ME ABOUT / MY DETENTION PAY"), ("humor", "BACK IN FIVE / AIRING UP"),
        ("diesel", "DIESEL / AT DAWN"), ("night", "LAST LOAD"), ("cb", "STAY ON 19"),
        ("trucking", "YARD CREW"), ("workwear", "DOCK CREW"),
    ],
    "winter": [
        ("mountain", "CHAIN LAW / HIGH COUNTRY"), ("reefer", "FROST OUTSIDE / FREIGHT INSIDE"),
        ("doubles", "TWO BOXES / BELOW ZERO"), ("cb", "CHAIN CHECK / CHANNEL 19"),
        ("workwear", "COLD SHIFT / ROAD CREW"), ("night", "BLACK ICE / BLUE HOUR"),
        ("reefer", "COLD HAUL"), ("mountain", "CHAIN CREW"), ("winter", "ICE MILES"),
    ],
    "christmas": [
        ("highway", "CHRISTMAS EVE / WESTBOUND"), ("reefer", "KEEP THE EGGNOG COLD"),
        ("doubles", "TWO TRAILERS / FULL OF CHEER"), ("cb", "SANTA COPIES / CLEAR TO ROLL"),
        ("mountain", "CHRISTMAS PASS / CHAIN CREW"), ("workwear", "HOLIDAY DOCK / NIGHT SHIFT"),
        ("christmas", "YULE HAUL"), ("christmas", "SLEIGH OPS"),
    ],
    "spring": [("trucking", "SPRING MILES / HEAVY IRON"), ("highway", "THAWED ROADS / OPEN LANES"),
               ("workwear", "APRIL RAIN / STEEL TOES"), ("mountain", "SNOWMELT / UP THE GRADE")],
    "summer": [("highway", "HOT ASPHALT / LONG MILES"), ("reefer", "COLD FREIGHT / SUMMER HEAT"),
               ("night", "DESERT MILES / AFTER DARK"), ("workwear", "HEAT ON / HAMMER DOWN")],
    "fall": [("highway", "OCTOBER MILES / LOW GEAR"), ("night", "EARLY DARK / LATE FREIGHT"),
             ("coffee", "HOT THERMOS / COLD DAWN"), ("mountain", "AUTUMN GRADE / WESTBOUND")],
}


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def normalize(value):
    return " ".join(re.findall(r"[A-Z0-9]+", value.upper()))


def related_phrase(first, second):
    if first == second:
        return True
    return min(len(first), len(second)) >= 13 and SequenceMatcher(None, first, second).ratio() >= .90


def seasonal(day):
    season = ("winter" if day.month in (12, 1, 2) else "spring" if day.month <= 5
              else "summer" if day.month <= 8 else "fall")
    events = active_events(day)
    major = next((row["slug"] for row in events if row["tier"] == "major"), None)
    minor = next((row["slug"] for row in events if row["tier"] == "minor"), None)
    if major == "winter-run":
        mix = {"everyday": 9, season: 8, "christmas": 8}
    elif major:
        mix = {"everyday": 15, season: 6, major: 4}
    else:
        mix = {"everyday": 17, season: 8}
    if minor:
        mix["everyday"] -= 2
        mix[season] -= 1
        mix[minor] = 3
    return mix


def custom_phrases():
    path = Path(__file__).with_name("linehaul_phrases.json")
    custom = json.loads(path.read_text(encoding="utf-8-sig"))
    allowed = {*EXTRA, "pfg"} | ({row["slug"] for row in event_rows(date.today().year)} - {"winter-run"})
    if not isinstance(custom, dict) or set(custom) - allowed:
        raise ValueError("linehaul_phrases.json uses an unknown theme")
    for theme, phrases in custom.items():
        if not isinstance(phrases, list):
            raise ValueError(f"Linehaul phrase theme {theme} must be a list")
        for phrase in phrases:
            if (not isinstance(phrase, list) or len(phrase) != 2
                    or not all(isinstance(value, str) for value in phrase)
                    or not re.fullmatch(r"[a-z][a-z0-9-]*", phrase[0])
                    or not normalize(phrase[1]) or len(phrase[1]) > 90
                    or len(phrase[1].split(" / ")) > 3):
                raise ValueError(f"Invalid Linehaul phrase in {theme}: {phrase!r}")
    return {theme: [(topic, slogan.strip().upper()) for topic, slogan in entries]
            for theme, entries in custom.items()}


def slogan_pool(holiday_themes=()):
    inherited = {"everyday": EVERYDAY, "winter": WINTER, "christmas": CHRISTMAS}
    pools = {theme: [(TOPICS[topic], slogan) for topic, slogan in inherited.get(theme, [])] + additions
             for theme, additions in EXTRA.items()}
    for theme, phrases in custom_phrases().items():
        if theme in pools or theme in holiday_themes:
            entries = pools.setdefault(theme, [])
            seen = {normalize(text) for _, text in entries}
            for topic, slogan in phrases:
                key = normalize(slogan)
                if key not in seen:
                    entries.append((topic, slogan))
                    seen.add(key)
    return pools


def mode_targets(weights):
    if set(weights) != set(MODE_TARGETS) or any(type(n) not in {int, float} or not 0 <= n < float("inf") for n in weights.values()):
        raise ValueError("Mode weights must be nonnegative numbers for native, hybrid and premium")
    total = sum(weights.values())
    if not total:
        raise ValueError("At least one design mode needs a positive weight")
    shares = {name: 25 * weight / total for name, weight in weights.items()}
    counts = {name: int(share) for name, share in shares.items()}
    for name in sorted(shares, key=lambda key: shares[key] - counts[key], reverse=True)[:25 - sum(counts.values())]:
        counts[name] += 1
    return counts


def candidate_sets(day, batch, library):
    rng = random.Random(f"{day}:{batch}")
    themes = seasonal(day)
    pools = slogan_pool(themes)
    for event in active_events(day):
        if event["slug"] in themes and event["slug"] not in pools:
            label = event["label"].upper().replace("’", "'")
            pools[event["slug"]] = [("trucking", f"{label} / {phrase}") for phrase in
                                    ("ROAD CREW", "NIGHT FREIGHT", "LINEHAUL", "HEAVY HAUL")]
    all_candidates = []
    for theme, slogans in pools.items():
        for topic, slogan in slogans:
            all_candidates.append({"mode": "native", "theme": theme, "slogan": slogan, "topic": topic})
    for art in library:
        for theme in art["seasons"]:
            if "premium" in art["modes"]:
                all_candidates.append({"mode": "premium", "theme": theme, "slogan": "", "artwork": art})
            if "hybrid" in art["modes"] and art["lettering"] == "":
                matches = [(topic, slogan) for topic, slogan in pools.get(theme, []) if topic in art["topics"]]
                for _, slogan in matches:
                    all_candidates.append({"mode": "hybrid", "theme": theme, "slogan": slogan, "artwork": art})
    for design in all_candidates:
        design["palette"] = (design["theme"] if design["theme"] in {"winter", "christmas"}
                             else rng.choice(("heritage", "reflective")))
        design["font"] = rng.choice(("condensed", "industrial", "mono"))
        if design["mode"] == "native":
            design["font"] = rng.choice(("condensed", "industrial"))
            options = ("industrial-stack", "road-stripes")
            if " / " in design["slogan"]:
                options = (*options, "highway-shield", "round-stamp")
        elif design["mode"] == "hybrid":
            options = (("hybrid-stack", "hybrid-arch") if len(normalize(design["slogan"])) <= 20
                       else ("hybrid-stack",))
        else:
            options = ("original",)
            design["font"] = "original"
            design["palette"] = "original"
        design["layout"] = rng.choice(options)
    rng.shuffle(all_candidates)
    all_candidates.extend(
        {"mode": "native", "theme": "everyday", "topic": topic, "slogan": slogan, "palette": "heritage",
         "font": "industrial", "layout": layout, "cap_only": True}
        for layout, slogan, topic in CAP_CONCEPTS
    )
    return all_candidates


def design_key(design):
    if art := design.get("artwork"):
        if design["mode"] == "premium":
            return digest("art:" + art["id"])[:24]
        return digest(f"hybrid:{art['id']}:{design['layout']}:{normalize(design['slogan'])}")[:24]
    return digest("slogan:" + normalize(design["slogan"]))[:24]


def compatibles(design, category):
    if design.get("cap_only"):
        return category == "hats"
    profile = PROFILES[category]
    if profile["placement"] == "embroidery":
        limit = 12 if category == "beanies" else 15
        words = design["slogan"].split(" / ")
        return (design["mode"] == "native" and
                (category != "hats" or len(words) <= 2) and all(len(line) <= limit for line in words))
    if profile["placement"] == "pocket-safe":
        words = design["slogan"].split(" / ")
        return (design["mode"] == "native" and len(words) <= 2 and
                all(len(line) <= 10 for line in words) and sum(map(len, words)) <= 17)
    if art := design.get("artwork"):
        return category in art["products"]
    return True


def ranked(candidates, category, modes, themes, counts, excluded):
    options = sorted(
        (item for item in candidates if item["theme"] in themes and modes[item["mode"]] > 0
         and design_key(item) not in excluded and compatibles(item, category)),
        key=lambda item: (-(modes[item["mode"]] - counts["mode"][item["mode"]] > 0),
                          -(themes[item["theme"]] - counts["theme"][item["theme"]] > 0),
                          counts["layout"][item["layout"]],
                          counts["palette"][item["palette"]]))
    if PROFILES[category]["placement"] not in {"embroidery", "pocket-safe"}:
        return options
    slot = counts["category"][category]
    layout = "clean-lettering"
    if category == "hats":
        plain = [item for item in options if not item.get("cap_only")]
        graphic = [item for item in options if item.get("cap_only") and item["layout"] != "cap-crest"]
        crests = [item for item in options if item["layout"] == "cap-crest"]
        if slot == 0:
            return crests + [dict(item, layout="cap-crest") for item in plain]
        if slot == 1:
            return [dict(item, layout="cap-lettering") for item in plain]
        # Stable for retries while giving both graphic families a chance across batches.
        if candidates and int(digest(candidates[0]["slogan"])[0], 16) % 2:
            graphic.reverse()
        return graphic + [dict(item, layout="cap-tractor") for item in plain]
    elif category == "beanies" and slot == 1 and candidates:
        # The shuffled candidate order gives repeatable variation for the same batch.
        layout = ("compact-emblem", "compact-stripes")[int(digest(candidates[0]["slogan"])[0], 16) % 2]
    return [dict(item, layout=layout) for item in options]


def counts_for(designs):
    return {field: Counter(item[field] for item in designs)
            for field in ("mode", "theme", "layout", "palette", "category")}


def drop_theme_targets(day, audience):
    """25 per brand: combined 15 holiday, 20 casual, 15 evergreen."""
    holidays = {"christmas" if row["slug"] == "winter-run" else row["slug"] for row in active_events(day)}
    # No eligible holiday means redirect its allocation to evergreen.
    holiday = 8 if audience == "public" else 7
    return {"holiday": holiday if holidays else 0, "casual": 10,
            "evergreen": 15 - (holiday if holidays else 0)}


def drop_candidates(day, batch, audience, library, phrases):
    """Use only owner-supplied artwork and phrases, never auto-invent substitutes."""
    holidays = {"christmas" if row["slug"] == "winter-run" else row["slug"] for row in active_events(day)}
    rng = random.Random(f"{day}:{batch}:{audience}")
    available = []
    groups = [("casual", "casual"), ("evergreen", "evergreen")]
    groups.extend(("holiday", "holiday/" + event) for event in sorted(holidays))
    for theme, group in groups:
        text = phrases.get(group, [])
        for phrase in text:
            available.append({"mode": "native", "theme": theme, "topic": "owner", "slogan": phrase,
                              "palette": rng.choice(("heritage", "reflective")), "font": rng.choice(("industrial", "condensed")),
                              "layout": rng.choice(("industrial-stack", "road-stripes"))})
        for asset in library:
            if asset.get("audience") != audience or group not in asset["seasons"]:
                continue
            if "hybrid" in asset["modes"]:
                for phrase in text:
                    available.append({"mode": "hybrid", "theme": theme, "slogan": phrase, "artwork": asset,
                                      "palette": rng.choice(("heritage", "reflective")), "font": rng.choice(("industrial", "condensed")),
                                      "layout": rng.choice(("hybrid-stack", "hybrid-arch")) if len(normalize(phrase)) <= 20 else "hybrid-stack"})
    rng.shuffle(available)
    return available
