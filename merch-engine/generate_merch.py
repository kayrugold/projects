"""Generate local art, or create a reviewed-by-owner Printify draft with --submit."""
import argparse
import json
import os
import random
import re
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps
from season import ROOT, current
from printify import Printify
from linehaul_batch import artwork as render_linehaul_artwork

GEAR = json.loads((Path(__file__).parent / "gear.json").read_text())
EVERYDAY = [
    "NIGHT LINE / HAUL CREW",
    "MILE AFTER / MILE",
    "YARD TO / YARD",
    "FIRST OUT / LAST IN",
    "KEEP THE / FREIGHT MOVING",
    "GRAVEYARD / DISPATCH",
    "DIESEL / BEFORE DAWN",
    "BLACK COFFEE / HEAVY IRON",
    "EIGHTEEN WHEELS / ZERO EXCUSES",
    "DROP & HOOK / ROLL ON",
    "PRE-TRIP / BEFORE SUNRISE",
    "MOUNTAIN GRADE / JAKE BRAKE",
    "OPEN ROAD / CLOSED CAB",
    "NIGHT SHIFT / FREIGHT RUNNER",
    "MILES PAID / IN DIESEL",
    "BETWEEN THE / DITCHES",
    "OUTRUN THE / WEATHER",
    "CHROME STACKS / LONG NIGHTS",
    "HEAVY HAUL / STEADY HANDS",
    "RUN HARD / STAY SAFE",
    "ASPHALT / THERAPY",
    "SLEEP IN / THE SLEEPER",
    "EARLY LOAD / LATE ARRIVAL",
    "NO SHORTCUTS / JUST MILES",
    "BUILT FOR / THE LONG HAUL",
    "SHIFT GEARS / NOT EXCUSES",
    "HIGHWAY / DISCIPLINE",
    "COAST TO / COAST FREIGHT",
    "TWO HANDS / TEN GEARS",
    "DAWN PATROL / LINEHAUL",
    "RED TAIL LIGHTS / OPEN MILES",
    "IRON HORSE / DIESEL BLOOD",
    "DISPATCHED / AT MIDNIGHT",
    "WHEEL TIME / EARNED",
    "STEEL CAB / GRITTY MILES",
    "ROLLING / THUNDER FREIGHT",
    "DEADHEAD / NO MORE",
    "LOGBOOK / FULL",
    "ALL WEATHER / ALL MILES",
    "WEST COAST / LINEHAUL",
    "KEEP ROLLING / STAY SHARP",
    "ROAD TESTED / CAB PROVEN",
    "SHIFT INTO / OVERDRIVE",
    "MILES BEFORE / SUNRISE",
    "FOURTEEN HOURS / ZERO DRAMA",
    "HIGHWAY GRIT / HEAVY STEEL",
    "OUTLAW / LINEHAUL",
    "HEADLIGHTS ON / WORLD OFF",
    "CLIMB THE GRADE / OWN THE PASS",
    "AIR BRAKES / & OPEN LANES",
    "FUEL UP / ROLL OUT",
    "BUILT ON / INTERSTATE FIVE",
    "STEEL WHEELS / LONG SHADOWS",
    "DIESEL SMOKE / MOUNTAIN AIR",
]
PFG_EVERYDAY = [
    "COLD CHAIN / HOT COFFEE",
    "REEFER RUNNING / ALL NIGHT",
    "DOCK TO / DOOR CREW",
    "FIRST STOP / BEFORE DAWN",
    "FOODSERVICE / NIGHT CREW",
    "YARD TO / DOCK",
    "HEAVY PALLETS / STEADY HANDS",
    "EARLY DISPATCH / ON TIME",
    "CREW BUILT / ROAD TESTED",
    "KEEP THE / KITCHEN STOCKED",
    "NIGHT ROUTE / PRO CREW",
    "ROLLING / HEAVY",
    "RAMP DOWN / WORK DONE",
    "ZERO MISSED / STOPS",
    "WAREHOUSE / TO HIGHWAY",
    "EARLY SHIFT / HEAVY LIFT",
    "CHILLED FREIGHT / WARM CREW",
    "BACKING INTO / TIGHT DOCKS",
    "BEFORE DAWN / WE DELIVER",
    "DOCK LIGHTS / ON AT FIVE",
    "COLD LOAD / TIGHT ROUTE",
    "COUNT IT / LOAD IT",
    "FOODSERVICE / ROAD CREW",
    "LAST STOP / LIGHTS OUT",
    "RAMP SET / ROUTE READY",
    "BACK DOOR / ON THE DOT",
]
COMEDY = [
    "I RUN ON / DIESEL & SARCASM",
    "DON'T HONK / GOVERNED AT 65",
    "ZERO TO SIXTY / EVENTUALLY",
    "YES I CAN / BACK THAT UP",
    "DISPATCH SAID / EASY LOAD",
    "COFFEE FIRST / PRE-TRIP SECOND",
    "CAUTION / UNCAFFEINATED DRIVER",
    "DOT INSPECTED / CAFFEINE DETECTED",
    "WEIGH STATION / CLOSED PLEASE",
    "MY OTHER RIDE / HAS 18 WHEELS",
    "NOT LOST / JUST DETOURING",
    "TRUST ME / I'M A NIGHT DRIVER",
    "I SPEAK FLUENT / CB RADIO",
    "SHIFT HAPPENS / KEEP ROLLING",
    "DOCK BUMPING / CHAMPION",
    "SLEEP IS FOR / DAY SHIFT",
    "POWERED BY / TRUCK STOP COFFEE",
    "NO I WON'T / HELP YOU MOVE",
    "STOP TAILGATING / I'M HEAVY",
    "ALLERGIC TO / MORNING TRAFFIC",
    "MY GPS HAS / TRUST ISSUES",
    "HOLD MY / THERMOS",
    "YES IT'S / HEAVY",
    "FOUR WHEELERS / PLEASE MERGE",
    "BLINKER MEANS / MOVE OVER",
    "I BRAKE FOR / WEIGH STATIONS",
    "NAPPING ON / MY THIRTY",
    "PROFESSIONAL / LANE HOLDER",
    "ASK ME ABOUT / MY LOGBOOK",
    "I DO MY OWN / STUNTS IN REVERSE",
    "MY CO-PILOT / HAS FOUR PAWS",
    "TRUCK DOG / ON BOARD",
    "FUELED BY / DARK ROAST",
    "DIESEL & / BLACK COFFEE",
    "GOOD DOGS / GREAT MILES",
    "FIRST COFFEE / THEN FREIGHT",
]
CARGO_EVERYDAY = [
    "FORGED IN CODE / TESTED ON THE ROAD",
    "FACTOR HUNTER / PRIME PRECISION",
    "XYRTANIA / BEYOND THE WORKSHOP",
    "INFINITE DRAFTING / NO BOUNDARIES",
    "ROUTE ATLAS / OUTRUN THE STORM",
    "ZERO SUBSCRIPTIONS / OWN YOUR TOOLS",
    "NUMBER THEORY / AFTER MIDNIGHT",
    "BUILD TOOLS / SOLVE PROBLEMS",
    "PETERBILT / DEV STUDIO",
    "MATH & IRON / BUILT TO LAST",
    "DEBUGGING / AT 65 MPH",
    "CRAFTED IN / THE FIELD DESK",
    "LATTICE EXPLORER / PURE SIGNAL",
    "NO CLOUD / NO PROBLEM",
    "SHIP REAL / SOFTWARE",
    "INDIE DEV / HEAVY IRON",
    "PRIMES NEVER / LIE",
    "CODE BY NIGHT / HAUL BY DAWN",
    "LOCAL FIRST / ZERO BLOAT",
    "PURE MATH / REAL STEEL",
    "WORKBENCH / TO HIGHWAY",
    "BUILT BY ONE / USED BY MANY",
]
HOLIDAY = {
    "winter-run": [
        "COLD START / WINTER RUN",
        "CHAIN LAW / READY",
        "BLACK ICE / HEAVY IRON",
        "SNOW PASS / NIGHT HAUL",
        "FROST ON / THE STACKS",
    ],
    "independence-day": [
        "FREIGHT RUN / JULY FOURTH",
        "AMERICAN / LINEHAUL",
        "STARS STRIPES / HEAVY IRON",
        "FREEDOM / ROLLS ON EIGHTEEN",
    ],
    "night-shift": [
        "MIDNIGHT / HAUL",
        "GRAVEYARD / LINEHAUL",
        "NIGHT OWL / DIESEL CREW",
    ],
    "memorial-day": ["MILES OF / REMEMBRANCE", "HONOR THE / FALLEN"],
    "veterans-day": ["HONOR THE / ROAD BEHIND", "PROUD TO / ROLL FREE"],
    "new-year": ["NEW YEAR / SAME ROUTE", "FRESH MILES / HEAVY IRON", "NEW LOGBOOK / SAME GRIT"],
    "st-patricks-day": ["LUCK RIDES / SHOTGUN", "GREEN LIGHTS / ALL NIGHT"],
    "fathers-day": ["DAD'S / DISPATCH", "BUILT LIKE / DAD'S RIG"],
    "labor-day": ["BUILT BY / WORKING HANDS", "EARNED ON / THE ASPHALT"],
    "driver-appreciation": ["THANK A / DRIVER", "NO TRUCKS / NO FREIGHT", "RESPECT THE / RIG"],
    "thanksgiving": ["THANKFUL FOR / OPEN ROADS", "HARVEST HAUL / HEAVY IRON", "GRATEFUL FOR / THE CREW"],
    "easter": ["SPRING RUN / FRESH MILES", "RISING SUN / OPEN HIGHWAY"],
    "valentines-day": ["LOVE THE / OPEN ROAD", "RIDE OR / DIE DISPATCH"],
    "mothers-day": ["MOM'S / DISPATCH", "BUILT STRONG / LIKE MOM"],
    "mlk-day": ["FORWARD / TOGETHER", "KEEP MOVING / FORWARD"],
    "presidents-day": ["AMERICAN / FREIGHT LINE", "COAST TO / COAST IRON"],
    "earth-day": ["OPEN SKIES / CLEAN MILES", "MOUNTAIN PASS / LINEHAUL"],
    "cinco-de-mayo": ["FIESTA / ON THE HIGHWAY", "ROLLING / STRONG"],
    "flag-day": ["STARS STRIPES / LINEHAUL", "FLY IT / HIGH"],
    "juneteenth": ["FREEDOM / ON THE ROAD", "ROLLING / FREE"],
    "graduation": ["EARNED THE / NEXT CHAPTER", "CLASS OF / HARD WORK", "NEW ROAD / AHEAD"],
    "summer-haul": ["SUN BAKED / ASPHALT RUN", "WINDOWS DOWN / DIESEL UP", "SUMMER MILES / HEAVY IRON", "HEAT WAVE / LINEHAUL"],
    "back-to-school": ["BACK TO / THE GRIND", "EARLY BELL / EARLY DISPATCH", "SHARP MIND / STEADY HANDS"],
}
COPY_CLOSERS = [
    "Cut for early dispatches, dock checks, and long highway stretches.",
    "Printed to hold up through shop grease, rain, and repeat washes.",
    "Built for drivers who start before sunrise and finish the run right.",
    "No-nonsense road gear made for the yard, the cab, and the miles between.",
    "Clean distressed workwear graphics that look better after a few thousand miles.",
]
FONT = ROOT / "assets/fonts/BlackOpsOne-Regular.ttf"


def font(size):
    return ImageFont.truetype(str(FONT), size)


def load_emblem(path, max_size):
    img = Image.open(path).convert("RGBA")
    r, g, b, _ = img.split()
    luma = ImageChops.lighter(ImageChops.lighter(r, g), b)
    # Key out near-black background cleanly while keeping crisp cream/amber lines.
    alpha = luma.point(lambda v: 0 if v < 36 else (255 if v > 85 else int((v - 36) * 255 / 49)))
    img.putalpha(alpha)
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    img.thumbnail(max_size, Image.Resampling.LANCZOS)
    return img



PRINT_STYLES = ("type-stack", "yard-patch", "highway-scene")
STICKER_STYLES = ("sticker-shield", "sticker-round", "sticker-ticket")
PFG_HOODIE_CANVAS = (4500, 3500)


def print_style(day, mode, category, gear_name, embroidery=False):
    """Rotate the composition without changing the stable Printify draft key."""
    if mode != "public" or embroidery:
        return None
    if category == "stickers":
        return STICKER_STYLES[day.toordinal() % len(STICKER_STYLES)]
    apparel = {"work-tees": 0, "hoodies": 1, "long-sleeves": 2,
               "pocket-tees": 1}
    if category not in apparel or not any(word in gear_name.lower()
                                          for word in ("tee", "shirt", "hoodie", "sweatshirt")):
        return None
    return PRINT_STYLES[(day.toordinal() + apparel[category]) % len(PRINT_STYLES)]


def diverse_print(size, slogan, style):
    """Draw original, print-safe compositions without an AI provider."""
    w, h = size
    canvas = Image.new("RGBA", size)
    draw = ImageDraw.Draw(canvas)
    cream, copper, teal, blue, dark = "#f4e5c8", "#ef9767", "#64c7b9", "#8fb8e8", "#202a35"

    def xy(x, y):
        return round(x * w), round(y * h)

    def poly(coords, fill):
        draw.polygon([xy(*point) for point in coords], fill=fill)

    def line(coords, fill, width=.012):
        draw.line([xy(*point) for point in coords], fill=fill, width=max(1, round(w * width)))

    def text_at(label, x, y, max_width, font_size, fill, anchor="mm"):
        fitted = font(max(1, round(w * font_size)))
        while fitted.size > 2 and fitted.getlength(label) > w * max_width:
            fitted = font(max(2, int(fitted.size * .93)))
        draw.text(xy(x, y), label, font=fitted, fill=fill, anchor=anchor)

    words = [part.strip() for part in slogan.split(" / ") if part.strip()]
    if len(words) == 1 and len(words[0]) > 13 and " " in words[0]:
        tokens = words[0].split()
        split = min(range(1, len(tokens)),
                    key=lambda n: abs(len(" ".join(tokens[:n])) - len(" ".join(tokens[n:]))))
        words = [" ".join(tokens[:split]), " ".join(tokens[split:])]

    def stack(x, y, width, max_font, step, colors, anchor="mm"):
        gap = min(step, .30 / max(1, len(words)-1))
        for idx, label in enumerate(words):
            text_at(label, x, y + (idx - (len(words)-1)/2) * gap,
                    width, min(max_font, max(.022, gap * h / w * .92)),
                    colors[idx % len(colors)], anchor)

    if style == "type-stack":
        text_at("LINEHAUL / FREIGHT CO.", .13, .29, .70, .033, cream, "lm")
        line([(.13,.335),(.86,.335)], copper)
        stack(.13, .49, .74, .17, .107, (cream, copper), "lm")
        line([(.13,.651),(.86,.651)], copper)
        text_at("LONG MILES. EARLY HOURS.", .13, .69, .70, .030, cream, "lm")
    elif style == "yard-patch":
        # Compact artwork within the existing print area, not a provider placement change.
        draw.rounded_rectangle([xy(.26,.32),xy(.74,.58)],
                               radius=round(w*.04), outline=teal, width=max(2,round(w*.012)))
        line([(.30,.393),(.70,.393)], teal, .006)
        text_at("LINEHAUL YARD CREW", .5, .362, .38, .031, teal)
        stack(.5, .458, .38, .050, .047, (cream,))
        text_at("DIESEL DIVISION", .5, .547, .38, .024, teal)
    elif style == "highway-scene":
        draw.ellipse([xy(.45,.25),xy(.55,.335)], fill=copper)
        poly([(.12,.46),(.30,.31),(.42,.40),(.52,.345),(.67,.415),(.77,.325),(.88,.46)], blue)
        poly([(.12,.46),(.46,.46),(.36,.60),(.12,.60)], teal)
        poly([(.54,.46),(.88,.46),(.88,.60),(.64,.60)], teal)
        line([(.50,.47),(.50,.493)], cream, .008)
        line([(.50,.515),(.50,.555)], cream, .012)
        line([(.50,.575),(.50,.605)], cream, .016)
        stack(.5, .702, .73, .087, .070, (cream, blue))
        text_at("LINEHAUL", .5, .806, .64, .034, copper)
    else:
        if style == "sticker-round":
            draw.ellipse([xy(.09,.09),xy(.91,.91)], fill=dark, outline=teal, width=max(2,round(w*.025)))
            accent = teal
        elif style == "sticker-ticket":
            draw.rounded_rectangle([xy(.085,.20),xy(.915,.80)], radius=round(w*.085),
                                   fill=dark, outline=blue, width=max(2,round(w*.022)))
            for y in (.35,.66):
                line([(.18,y),(.82,y)], blue, .009)
            accent = blue
        else:
            coords=[(.12,.27),(.26,.14),(.74,.14),(.88,.27),(.88,.67),(.50,.87),(.12,.67)]
            poly(coords, dark)
            line(coords+[coords[0]], copper, .020)
            accent = copper
        text_at("LINEHAUL", .5, .31, .55, .055, accent)
        stack(.5, .505, .58, .105, .086, (cream, accent))
        text_at("FREIGHT DIVISION", .5, .704, .55, .039, accent)
    return canvas


def art(mode, size, slogan, seed, logo_path, backdrop=None, embroidery=False, style=None):
    if style and not embroidery:
        return diverse_print(size, slogan, style)
    w, h = size
    rng = random.Random(seed)
    canvas = Image.new("RGBA", size)
    def points(items):
        return [(round(x*w), round(y*h)) for x, y in items]

    cream = "#f5ead4" if embroidery else "#e9d8af"
    amber = "#eab77c"
    draw = ImageDraw.Draw(canvas)

    if embroidery:
        # Clean, bold, stitch-ready emblem — thick outlines, solid colors, zero grit speckle.
        frame = [(0.08,.18),(.50,.08),(.92,.18),(.88,.76),(.50,.92),(.12,.76)]
        draw.polygon(points(frame), fill=None, outline=cream, width=max(10, w//34))
        draw.line(points([(.18,.34),(.82,.34)]), fill=amber, width=max(8, w//42))
        draw.line(points([(.22,.72),(.78,.72)]), fill=amber, width=max(8, w//42))
        if mode == "pfg" and logo_path and Path(logo_path).is_file():
            logo = Image.open(logo_path).convert("RGBA")
            logo.thumbnail((int(w*.44), int(h*.14)), Image.Resampling.LANCZOS)
            canvas.alpha_composite(logo, ((w-logo.width)//2, int(h*.24)-logo.height//2))
        else:
            draw.text((w/2, h*.24), "LINEHAUL", font=font(w//13), fill=amber, anchor="mm")
        lines = slogan.split(" / ")
        for index, line in enumerate(lines):
            fitted = font(w//7)
            while fitted.getlength(line) > w*.74:
                fitted = font(fitted.size - 2)
            draw.text((w/2, h*(.53+(index-(len(lines)-1)/2)*.145)), line, font=fitted, fill=cream, anchor="mm")
        draw.text((w/2, h*.81), "EST. ON THE ROAD", font=font(w//24), fill=cream, anchor="mm")
        return canvas

    # Only stickers need a solid dark backing; apparel/mugs/tumblers print ink-only on transparent
    # so the garment fabric shows through cleanly (no stiff opaque "giant block" slab).
    is_sticker = (w == 830 and h == 830)
    layout = "sticker" if is_sticker else rng.choice(["open-emblem", "ring-crest", "hollow-shield", "workwear-bars"])

    all_emblems = sorted((ROOT / "assets/emblems").glob("*.png")) if (ROOT / "assets/emblems").is_dir() else []
    if mode == "cargo":
        emblems = [e for e in all_emblems if e.stem.startswith("cargo-")] or all_emblems
    else:
        emblems = [e for e in all_emblems if not e.stem.startswith("cargo-")] or all_emblems

    footer_label = {"cargo": "ANDY'S DEV STUDIO", "pfg": "P F G"}.get(mode, "L I N E H A U L")

    if layout == "sticker":
        badge = [(0.10,.22),(.22,.10),(.78,.10),(.90,.22),(.90,.78),(.78,.90),(.22,.90),(.10,.78)]
        draw.polygon(points(badge), fill="#1b2023", outline=cream, width=max(4, w//68))
    elif layout == "hollow-shield":
        shield = [(0.16,.18),(.50,.12),(.84,.18),(.82,.68),(.70,.80),(.50,.88),(.30,.80),(.18,.68)]
        draw.polygon(points(shield), fill=None, outline=cream, width=max(4, w//90))
    elif layout == "ring-crest":
        pad = int(w * .13)
        top_y = int(h * .14)
        ring_d = min(w - pad * 2, int(h * .72))
        x0 = (w - ring_d) // 2
        y0 = (h - ring_d) // 2
        draw.ellipse((x0, y0, x0 + ring_d, y0 + ring_d), outline=cream, width=max(4, w//95))
        inset = max(14, w // 48)
        draw.ellipse((x0 + inset, y0 + inset, x0 + ring_d - inset, y0 + ring_d - inset), outline=amber, width=max(2, w//160))
    elif layout == "workwear-bars":
        draw.line(points([(.18,.20),(.82,.20)]), fill=amber, width=max(4, w//110))
        draw.line(points([(.24,.225),(.76,.225)]), fill=cream, width=max(2, w//180))
        draw.line(points([(.24,.775),(.76,.775)]), fill=cream, width=max(2, w//180))
        draw.line(points([(.18,.80),(.82,.80)]), fill=amber, width=max(4, w//110))
    else:
        # open-emblem: clean floating graphic + subtle flanked rules, zero box
        draw.line(points([(.16,.54),(.28,.54)]), fill=amber, width=max(3, w//130))
        draw.line(points([(.72,.54),(.84,.54)]), fill=amber, width=max(3, w//130))

    # Top brand / PFG mark
    if mode == "pfg" and logo_path and Path(logo_path).is_file():
        logo = Image.open(logo_path).convert("RGBA")
        logo.thumbnail((int(w*.34), int(h*.095)), Image.Resampling.LANCZOS)
        canvas.alpha_composite(logo, ((w - logo.width)//2, int(h*.265) - logo.height//2))
    else:
        top_brand = "ANDY'S DEV STUDIO" if mode != "cargo" else "THE CARGO BAY"
        draw.text((w/2, h*.265), top_brand, font=font(w//28), fill=amber, anchor="mm")

    # Emblem (cleanly keyed transparent on fabric)
    if emblems:
        emblem_box = (int(w*.38), int(h*.23)) if layout == "open-emblem" else (int(w*.32), int(h*.20))
        emblem = load_emblem(rng.choice(emblems), emblem_box)
        canvas.alpha_composite(emblem, ((w - emblem.width)//2, int(h*.44) - emblem.height//2))
        text_center = .645
        line_step = .088
        max_font = w // 10
    else:
        text_center = .52
        line_step = .112
        max_font = w // 8

    lines = slogan.split(" / ")
    for index, line in enumerate(lines):
        fitted = font(max_font)
        while fitted.getlength(line) > w * .68:
            fitted = font(fitted.size - 2)
        draw.text((w/2, h*(text_center + (index - (len(lines)-1)/2) * line_step)), line, font=fitted, fill=cream, anchor="mm")

    draw.text((w/2, h*.795), footer_label, font=font(w//32), fill=amber if layout == "workwear-bars" else cream, anchor="mm")

    # Subtle vintage screen-print distress (gentle, breathable)
    distress = Image.new("1", size, 1)
    scratch = ImageDraw.Draw(distress)
    for _ in range(max(700, w * 3 // 2)):
        x, y = rng.randrange(w), rng.randrange(h)
        r = rng.randrange(1, max(2, w // 360))
        scratch.ellipse((x, y, x + r * 2, y + r), fill=0)
    canvas.putalpha(ImageChops.multiply(canvas.getchannel("A"), distress.convert("L")))
    return canvas


def lifestyle(design, path, output):
    template = Image.open(path).convert("RGBA")
    x,y,w,h = json.loads(path.with_suffix(".json").read_text())["box"]
    ink = ImageOps.contain(design, (w,h), Image.Resampling.LANCZOS)
    x += (w-ink.width)//2
    y += (h-ink.height)//2
    cloth = template.crop((x,y,x+ink.width,y+ink.height)).convert("L")
    # Normalize dark fabric while preserving the template's wrinkles and lighting.
    lighting = ImageOps.autocontrast(cloth, cutoff=2).point(lambda value: 132 + value*123//255)
    shadowed = ImageChops.multiply(ink.convert("RGB"), Image.merge("RGB",(lighting,)*3))
    shadowed.putalpha(ink.getchannel("A"))
    template.alpha_composite(shadowed,(x,y))
    template.convert("RGB").save(output,quality=86)


def ai_art():
    """Optional Workers AI via REST. Explicit opt-in is required."""
    import base64
    import io
    import requests
    root = "https://api.cloudflare.com/client/v4/accounts/" + os.environ["CF_ACCOUNT_ID"] + "/ai/run/"
    auth = {"Authorization": "Bearer " + os.environ["CF_AI_TOKEN"]}
    image = requests.post(root + "@cf/black-forest-labs/flux-1-schnell", headers=auth,
                          json={"prompt":"Abstract dark distressed asphalt texture, burnt copper and black, no objects, no text"},timeout=90)
    image.raise_for_status()
    payload = image.json()["result"]["image"] if "json" in image.headers.get("Content-Type","") else None
    return Image.open(io.BytesIO(base64.b64decode(payload) if payload else image.content)).copy()


def ai_copy(slogan):
    import requests
    root = "https://api.cloudflare.com/client/v4/accounts/" + os.environ["CF_ACCOUNT_ID"] + "/ai/run/"
    response = requests.post(root + "@cf/meta/llama-3.1-8b-instruct",
                             headers={"Authorization":"Bearer " + os.environ["CF_AI_TOKEN"]},
                             json={"prompt":f"Write exactly one concise workwear tagline for {slogan}. No price, claims, brands or facts.","max_tokens":36},timeout=45)
    response.raise_for_status()
    return " ".join(response.json()["result"]["response"].split())[:180]


def placement(api, gear, args):
    if args.template:
        ref = api.shop_request("GET", f"products/{args.template}.json")
        variants = [{"id":v["id"],"price":gear["price"] + surcharge(v["title"]),"is_enabled":True}
                    for v in ref["variants"] if v.get("is_enabled") and v.get("is_available",True)]
        enabled = {v["id"] for v in variants}
        # The reference product can contain separate print regions for different variants.
        areas = []
        for area in ref["print_areas"]:
            ids = [i for i in area["variant_ids"] if i in enabled]
            if not ids:
                continue
            matches = [p for p in area["placeholders"] if p["position"] == args.position]
            if len(matches) != 1 or len(matches[0]["images"]) != 1:
                raise ValueError("Reference needs one artwork layer in the specified position per enabled variant")
            match = matches[0]
            if match.get("decoration_method") == "embroidery" or "embroidery" in match["position"]:
                raise ValueError("The distressed raster is for printing. Use a printed cap reference.")
            layer = {key:match["images"][0][key] for key in ("x","y","scale","angle") if key in match["images"][0]}
            placeholder = {"position":args.position,"images":[layer]}
            areas.append({"variant_ids":ids,"placeholders":[placeholder]})
        if not variants or {i for area in areas for i in area["variant_ids"]} != enabled:
            raise ValueError("The reference placement must cover all enabled variants")
        return ref["blueprint_id"],ref["print_provider_id"],variants,areas

    gear_id = args.blueprint or gear.get("blueprint")
    if not gear_id:
        blueprints = api.request("GET","/catalog/blueprints.json")
        q = gear["query"].lower()
        matches = [b for b in blueprints if q in b["title"].lower() and not any(w in b["title"].lower() for w in ("youth","kids","toddler","baby","women"))]
        if not matches:
            matches = [b for b in blueprints if q in b["title"].lower()]
        if not matches:
            raise ValueError(f"No Printify catalog blueprint matches query {gear['query']!r}")
        gear_id = matches[0]["id"]
    providers = api.request("GET",f"/catalog/blueprints/{gear_id}/print_providers.json")
    if not providers:
        raise ValueError(f"No print providers available for blueprint {gear_id}")
    provider_id = args.provider
    if provider_id not in {p["id"] for p in providers}:
        if provider_id is not None:
            raise ValueError(f"Set --provider for blueprint {gear_id}: " + str([(p["id"],p["title"]) for p in providers]))
        preferred = ("monster digital", "swiftpod", "printify choice", "spod", "district photo")
        chosen = next((p for name in preferred for p in providers if name in p.get("title","").lower()), providers[0])
        provider_id = chosen["id"]
    source = api.request("GET",f"/catalog/blueprints/{gear_id}/print_providers/{provider_id}/variants.json?show-out-of-stock=0")
    all_variants = source.get("variants") or []
    is_apparel = args.category in {"work-tees","pocket-tees","long-sleeves","hoodies"}

    is_embroidery = bool(gear.get("embroidery"))

    def pick_position(v):
        all_phs = v.get("placeholders",[])
        if is_embroidery:
            emb = [p for p in all_phs if "embroidery" in p.get("position","").lower() or p.get("decoration_method") == "embroidery"]
            if emb:
                front_emb = next((p["position"] for p in emb if "front" in p.get("position","").lower()), None)
                return front_emb or emb[0]["position"]
            return all_phs[0]["position"] if all_phs else None
        phs = [p for p in all_phs if "embroidery" not in p.get("position","").lower() and p.get("decoration_method") != "embroidery"]
        if not phs:
            return None
        if any(p["position"] == args.position for p in phs):
            return args.position
        return phs[0]["position"]

    chosen_position = None
    variants = []
    for variant in all_variants:
        options = variant.get("options") or {}
        pos = pick_position(variant)
        if not pos:
            continue
        if is_apparel:
            color_ok = options.get("color","").lower() in args.colors
            size_ok = options.get("size","").upper() in {"S","M","L","XL","2XL","3XL","4XL","5XL","XXL","XXXL"}
            if not (color_ok and size_ok):
                continue
        else:
            color_val = options.get("color","").lower()
            if color_val and args.category in {"hats","distressed-hats","beanies"} and not any(c in color_val for c in ("black","navy","charcoal","heather","grey","gray","olive","spruce")):
                continue
        if chosen_position is None:
            chosen_position = pos
        if pos != chosen_position:
            continue
        variants.append({"id":variant["id"],"price":gear["price"]+surcharge(options.get("size","") or variant.get("title","")),"is_enabled":True})

    if not variants:
        for variant in all_variants[:12]:
            pos = pick_position(variant)
            if not pos:
                continue
            if chosen_position is None:
                chosen_position = pos
            if pos != chosen_position:
                continue
            options = variant.get("options") or {}
            variants.append({"id":variant["id"],"price":gear["price"]+surcharge(options.get("size","") or variant.get("title","")),"is_enabled":True})

    if not variants or not chosen_position:
        raise ValueError(f"No printable catalog variants found for blueprint {gear_id} provider {provider_id}")
    scale = .95 if args.category in {"mugs", "tumblers"} or any(w in gear["name"].lower() for w in ("mug","tumbler","cup","mat")) else (.85 if args.category in {"hats","distressed-hats","beanies"} else .9)
    return gear_id,provider_id,variants,[{"variant_ids":[v["id"] for v in variants],
             "placeholders":[{"position":chosen_position,"images":[{"x":.5,"y":.5,"scale":scale,"angle":0}]}]}]


def surcharge(title):
    return 400 if re.search(r"(?<!\w)(2XL|3XL|4XL|5XL|XXL|XXXL)(?!\w)",title,re.I) else 0


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=["public","pfg","cargo"],default="public")
    parser.add_argument("--category",choices=GEAR,default="work-tees")
    parser.add_argument("--date",type=date.fromisoformat,default=datetime.now(ZoneInfo("America/Los_Angeles")).date())
    parser.add_argument("--logo",type=Path,default=ROOT/"assets/pfg_logo.png")
    parser.add_argument("--out",type=Path,default=ROOT/"output")
    parser.add_argument("--submit",action="store_true")
    parser.add_argument("--template")
    parser.add_argument("--blueprint",type=int)
    parser.add_argument("--custom-title")
    parser.add_argument("--custom-slogan")
    parser.add_argument("--provider",type=int)
    parser.add_argument("--position",default="front")
    parser.add_argument("--colors",nargs="+",type=str.lower,default=["black","navy"])
    parser.add_argument("--workers-ai",action="store_true")
    parser.add_argument("--linehaul-symbol")
    parser.add_argument("--linehaul-layout",type=int,default=0)
    parser.add_argument("--design-slot")
    args=parser.parse_args()
    event=current(args.date)
    gear=dict(GEAR[args.category])
    if args.custom_title:
        gear["name"]=args.custom_title.strip()
        low=gear["name"].lower()
        if any(w in low for w in ("beanie","cap","hat","visor")):
            gear["embroidery"]=True
            gear["copy"]="Structured headwear with a bold stitched front emblem."
        elif any(w in low for w in ("mug","tumbler","cup","bottle")):
            gear["copy"]="Durable studio drinkware built for early mornings and long shifts."
        elif any(w in low for w in ("mat","pad","poster","canvas")):
            gear["copy"]="Heavy-duty workbench and desk gear built to handle daily use."
        else:
            gear["copy"]="Road-tested workwear and studio gear built for daily miles."
    custom_slug = re.sub(r"[^a-z0-9]+", "-", (args.custom_slogan or "").lower()).strip("-")[:24]
    seed=f"{args.date}-{args.mode}-{args.category}" + (f"-bp{args.blueprint}" if args.blueprint and args.blueprint != GEAR[args.category].get("blueprint") else "") + (f"-{custom_slug}" if custom_slug else "")
    if args.design_slot:
        seed += "-" + re.sub(r"[^a-zA-Z0-9_-]", "", args.design_slot)
    rng_copy=random.Random(seed)
    roll=rng_copy.random()
    is_holiday_item=bool(event and roll < 0.40 and not args.custom_slogan)
    if args.custom_slogan:
        slogan = args.custom_slogan.strip().upper()
    elif is_holiday_item and args.mode != "cargo":
        pool=HOLIDAY[event["slug"]]
        slogan=rng_copy.choice(pool) if isinstance(pool, list) else pool
    elif args.mode == "cargo":
        slogan=rng_copy.choice(CARGO_EVERYDAY)
    elif (event and roll >= 0.75) or (not event and roll >= 0.60):
        slogan=rng_copy.choice(COMEDY)
    else:
        pool=(PFG_EVERYDAY + EVERYDAY) if args.mode=="pfg" else EVERYDAY
        slogan=rng_copy.choice(pool)
    from linehaul_plan import GARMENTS, PROFILES, compatibles, slogan_pool
    public_profile = PROFILES.get(args.category) if args.mode == "public" else None
    if public_profile:
        slogan = " / ".join(line.strip() for line in slogan.split("/") if line.strip())
        layout = "cap-lettering" if args.category == "hats" else "industrial-stack"
        design = {"mode": "native", "layout": layout, "palette": "heritage",
                  "font": "industrial", "slogan": slogan}
        if not slogan or not compatibles(design, args.category):
            if args.custom_slogan:
                parser.error("Use a short, bold slogan that fits the pocket or embroidery placement.")
            compatible = [phrase for entries in slogan_pool().values() for _, phrase in entries
                          if compatibles({**design, "slogan": phrase}, args.category)]
            slogan = design["slogan"] = rng_copy.choice(compatible)
    title=f"{slogan.replace(' / ',' ').title()} | {gear['name']}"
    tags=[args.mode,args.category,"merch:"+seed]
    if is_holiday_item and args.mode != "cargo":
        tags.extend(["holiday",event["slug"]])
    description=f"{slogan.replace(' / ','. ')}. {gear['copy']} {rng_copy.choice(COPY_CLOSERS)}"
    if args.workers_ai:
        description += " " + ai_copy(slogan)
    if args.mode=="public":
        description += " Original Linehaul Outfitters road gear."
    if args.mode=="pfg" and not args.logo.is_file():
        parser.error("Put the approved pfg_logo.png in assets/ or provide --logo")
    args.out.mkdir(parents=True,exist_ok=True)
    is_emb = bool(gear.get("embroidery"))
    is_wrap = args.category in {"mugs", "tumblers"} or any(w in gear["name"].lower() for w in ("mug","tumbler","cup","bottle","mat","pad"))
    style = None if is_wrap else print_style(args.date, args.mode, args.category, gear["name"], is_emb)
    if public_profile:
        from linehaul_render import render
        img, available_width = render(design, public_profile)
        style = design["layout"]
    elif args.category == "stickers":
        img = art(args.mode,(830,830),slogan,seed,args.logo,ai_art() if args.workers_ai and not style else None,embroidery=False,style=style)
    elif is_emb:
        img = art(args.mode,(1800,1200),slogan,seed,args.logo,None,embroidery=True)
    elif is_wrap:
        # Render crisp dual-sided panoramic wraparound (2700x1150) so mugs/tumblers/mats NEVER clip top or bottom.
        badge = art(args.mode,(1050,1050),slogan,seed,args.logo,ai_art() if args.workers_ai and not style else None,embroidery=False,style=style)
        img = Image.new("RGBA",(2700,1150),(0,0,0,0))
        img.alpha_composite(badge,(175,50))
        img.alpha_composite(badge,(1475,50))
    else:
        size = PFG_HOODIE_CANVAS if args.mode == "pfg" and args.category == "hoodies" else (4500, 5400)
        img = art(args.mode,size,slogan,seed,args.logo,ai_art() if args.workers_ai and not style else None,embroidery=False,style=style)
    if args.linehaul_symbol and not public_profile:
        img = render_linehaul_artwork(img.size, slogan, args.linehaul_symbol, args.linehaul_layout, font, is_emb)
        style = "linehaul-" + args.linehaul_symbol + "-" + str(args.linehaul_layout)
    if args.category == "stickers" and not public_profile:
        from linehaul_render import cohesive_sticker, trimmed
        img = cohesive_sticker(trimmed(img))
    pfg_fit = args.mode == "pfg" and args.category in {"work-tees", "hoodies", "stickers"}
    if pfg_fit:
        from linehaul_render import trimmed
        img = trimmed(img)
        available_width = img.width
    png=args.out/f"{seed}.png"
    img.save(png,dpi=(300,300))
    previews=[]
    for template in (() if public_profile else sorted((ROOT/"assets/mockups").glob(f"{args.category}-*.png"))):
        preview=args.out/f"{seed}-{template.stem}.webp"
        lifestyle(img,template,preview)
        previews.append(str(preview))
    result={"title":title,"tags":tags,"description":description,"art":str(png),"previews":previews,"design_style":style or "classic"}
    if args.submit:
        api=Printify()
        api.verify_api_shop()
        product=next((p for p in api.products() if "merch:"+seed in (p.get("tags") or [])),None)
        if product is None:
            if public_profile or pfg_fit:
                from linehaul_print import print_area, resolve, with_upload
                from linehaul_render import garment_contrast
                options = {key: getattr(args, key) for key in ("template", "blueprint", "provider", "colors")}
                if args.position != "front":
                    options["position"] = args.position
                catalog = resolve(api, args.category, options)
                contrast = {color: garment_contrast(img, value) for color, value in GARMENTS.items()}
                product_placement = print_area(args.category, design if public_profile else {}, img,
                                               available_width, catalog, contrast)
                product_placement = with_upload(product_placement, api.upload(png))
            else:
                blueprint,provider,variants,areas=placement(api,gear,args)
                artwork=api.upload(png)
                for area in areas:
                    area["placeholders"][0]["images"][0]["id"]=artwork
                product_placement = {"blueprint_id": blueprint, "print_provider_id": provider,
                                     "variants": variants, "print_areas": areas}
            product=api.shop_request("POST","products.json",json={"title":title,"description":description,
                "tags":tags,"visible":False,**product_placement})
        result.update(product_id=product["id"],printify_mockups=product.get("images") or [],
                      variants=[{key: variant[key] for key in ("id","title","price","cost") if key in variant}
                                for variant in product.get("variants",[]) if variant.get("is_enabled")])
    (args.out/f"{seed}.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
