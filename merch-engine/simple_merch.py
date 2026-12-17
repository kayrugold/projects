"""Fit owner-approved designs to actual Printify blanks; create unpublished drafts only."""
import base64
from collections import defaultdict
from datetime import datetime
import json
import math
import os
from pathlib import Path
import random
import re
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
GEAR = json.loads((Path(__file__).with_name("gear.json")).read_text())
APPAREL = {"work-tees", "pocket-tees", "long-sleeves", "hoodies"}
HEADWEAR = {"hats", "distressed-hats", "beanies"}
PREFERRED = ("monster digital", "swiftpod", "printify choice", "spod", "district photo")
BATCH_SIZE = 25
DAILY_CATEGORIES = ("hats", "work-tees", "hoodies", "stickers", "mugs")
THEME_COUNTS = {"holiday": 8, "casual": 11, "evergreen": 6}


def trim(image):
    image = image.convert("RGBA")
    bounds = image.getchannel("A").getbbox()
    if not bounds:
        raise ValueError("Artwork has no visible pixels")
    return image.crop(bounds)


def fit(image_size, placeholder):
    """Fit the actual trimmed PNG without distortion; visible top at 2.5%."""
    w, h = image_size
    pw, ph = placeholder["width"], placeholder["height"]
    if min(w, h, pw, ph) <= 0:
        raise ValueError("Invalid print area dimensions")
    aspect = pw * h / (ph * w)
    scale = math.floor(min(.94, .945 / aspect) * 10000) / 10000
    if scale <= 0:
        raise ValueError("Invalid artwork aspect")
    return {"x": .5, "y": .025 + scale * aspect / 2, "scale": scale, "angle": 0}


def rank_position(category, ph, position=None):
    p = ph["position"].lower()
    if position:
        return 100 if p == position.lower() else 0
    emb = "embroidery" in (p + str(ph.get("decoration_method", ""))).lower()
    if category == "pocket-tees":
        return 90 if "pocket" in p else 85 if "chest" in p else 60 if "front" in p else 10
    if category in HEADWEAR:
        return 90 if "front" in p and emb else 80 if "front" in p else 70 if emb else 10
    return 90 if "front" in p and not emb else 80 if "wrap" in p else 70 if not emb else 10


def resolve_blank(api, category, config):
    gear = {**GEAR.get(category, GEAR["work-tees"]), **config}
    reference = api.shop_request("GET", f"products/{config['template']}.json") if config.get("template") else None
    blueprint = config.get("blueprint") or (reference or {}).get("blueprint_id") or gear.get("blueprint")
    if not blueprint:
        blanks = api.request("GET", "/catalog/blueprints.json")
        query = gear["query"].lower()
        matches = [b for b in blanks if query in b["title"].lower()]
        if not matches and category == "mugs":
            matches = [b for b in blanks if "mug" in b["title"].lower()]
        if not matches:
            raise ValueError(f"No blueprint for {category}")
        blueprint = matches[0]["id"]
    base = f"/catalog/blueprints/{blueprint}/print_providers"
    providers = api.request("GET", base + ".json")
    preferred = config.get("provider") or (reference or {}).get("print_provider_id")
    providers = sorted(providers, key=lambda p: (p["id"] != preferred if preferred else False,
        next((i for i, name in enumerate(PREFERRED) if name in p["title"].lower()), len(PREFERRED))))
    if preferred:
        providers = [p for p in providers if p["id"] == preferred]
    allowed = {v["id"] for v in reference["variants"] if v.get("is_enabled")} if reference else None
    for provider in providers:
        source = api.request("GET", f'{base}/{provider["id"]}/variants.json?show-out-of-stock=0')
        choices = []
        for v in source.get("variants", []):
            if allowed is not None and v["id"] not in allowed:
                continue
            options = v.get("options", {})
            if config.get("colors") and options.get("color", "").lower() not in [c.lower() for c in config["colors"]]:
                continue
            phs = [p for p in v.get("placeholders", []) if p.get("width", 0) > 0 and p.get("height", 0) > 0]
            if not phs:
                continue
            ph = max(phs, key=lambda p: rank_position(category, p, config.get("position")))
            if rank_position(category, ph, config.get("position")) == 0:
                continue
            extra = 400 if re.search(r"(?<!\w)(2XL|3XL|4XL|5XL|XXL|XXXL)(?!\w)", str(options.get("size", "")), re.I) else 0
            choices.append((v["id"], int(gear["price"]) + extra, ph))
        if choices:
            # Prefer dark apparel where available; avoid white lettering on white shirts.
            dark = {v["id"] for v in source["variants"] if str(v.get("options", {}).get("color", "")).lower() in
                    {"black", "navy", "charcoal", "dark heather", "dark gray", "dark grey"}}
            if category in APPAREL | HEADWEAR and not reference and not config.get("colors"):
                suitable = [v for v in choices if v[0] in dark]
                choices = suitable or choices
            return blueprint, provider["id"], choices
    raise ValueError(f"No printable variants for {category} blueprint {blueprint}")


def placement(catalog, image_size, upload_id):
    blueprint, provider, choices = catalog
    variants, grouped = [], defaultdict(list)
    for vid, price, ph in choices:
        layer = fit(image_size, ph)
        key = (ph["position"], ph.get("decoration_method"), layer["y"], layer["scale"])
        grouped[key].append(vid)
        variants.append({"id": vid, "price": price, "is_enabled": True})
    areas = []
    for (position, method, y, scale), ids in grouped.items():
        placeholder = {"position": position, "images": [{"id": upload_id, "x": .5, "y": y, "scale": scale, "angle": 0}]}
        if method:
            placeholder["decoration_method"] = method
        areas.append({"variant_ids": ids, "placeholders": [placeholder]})
    return {"blueprint_id": blueprint, "print_provider_id": provider, "variants": variants, "print_areas": areas}


def phrase_image(phrase, width=3200, dark=False, seed="default"):
    lines = [x.strip() for x in phrase.upper().split("/") if x.strip()]
    if not lines:
        raise ValueError("Empty phrase")
    fonts = [str(ROOT / "assets/fonts/BlackOpsOne-Regular.ttf"), "DejaVuSans-Bold.ttf", "DejaVuSerif-Bold.ttf", "DejaVuSansCondensed-Bold.ttf", "LiberationSans-Bold.ttf"]
    available = []
    for candidate in fonts:
        try: ImageFont.truetype(candidate, 24); available.append(candidate)
        except OSError: pass
    rng = random.Random(seed)
    font_name = rng.choice(available or ["DejaVuSans-Bold.ttf"])
    fill, outline = rng.choice([("#f4e6c9","#252321"),("#b4d6e6","#202b36"),("#edc18d","#342523"),("#f7f7ed","#213b54"),("#d9dfce","#26342d")])
    font = ImageFont.truetype(font_name, 380)
    canvas = Image.new("RGBA", (width, 520 * len(lines)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    for index, line in enumerate(lines):
        size = min(380, int(380 * (width - 80) / max(1, draw.textlength(line, font=font))))
        use = ImageFont.truetype(font_name, max(size, 12))
        draw.text((width / 2, 260 + index * 520), line, font=use, anchor="mm",
                  fill=outline if dark else fill, stroke_width=7,
                  stroke_fill=fill if dark else outline)
    return trim(canvas)


def compose(phrase, asset=None, logo=None, style="hybrid", seed="default", category="work-tees"):
    from merch_style import native_art
    pictures = []
    if asset:
        with Image.open(asset) as source: pictures.append(trim(source))
    if style == "native" and phrase: pictures.append(native_art(phrase, seed))
    if logo:
        with Image.open(logo) as source: pictures.append(trim(source))
    if not phrase and not pictures: raise ValueError("No approved artwork or phrase configured")
    if not phrase and len(pictures) == 1: return pictures[0]
    target = 3200
    gap = 60
    layers = [ImageOps.contain(p, (target, 2100 if category not in HEADWEAR else 1250), method=Image.Resampling.LANCZOS) for p in pictures]
    if phrase:
        rng = random.Random(str(seed)+":layout")
        lines = [x.strip() for x in phrase.split("/") if x.strip()]
        if layers and category not in HEADWEAR and len(lines) > 1:
            layers = [phrase_image(lines[0],seed=seed), *layers, phrase_image(" / ".join(lines[1:]),seed=seed)]
        elif layers and rng.choice([True,False]):
            layers.insert(0, phrase_image(phrase,seed=seed))
        else: layers.append(phrase_image(phrase,seed=seed))
    if len(layers) == 1: return layers[0]
    out = Image.new("RGBA", (target, sum(p.height for p in layers) + gap * (len(layers)-1)))
    y = 0
    for layer in layers:
        out.alpha_composite(layer, ((target-layer.width)//2,y)); y += layer.height+gap
    return trim(out)


def approved_assets(root, day):
    """Reuse the owner-maintained archive. Explicit exclusions and derivatives are respected."""
    from linehaul_library import MANIFEST, read_manifest
    root = Path(root)
    audit = root / "artwork-review.json"
    reviews = json.loads(audit.read_text()) if audit.exists() else {}
    assets = {t: [] for t in THEME_COUNTS}
    keys = event_keys(day)
    for row in read_manifest(root / MANIFEST):
        review = reviews.get(str(row["id"]), {})
        if review.get("exclude"):
            continue
        path = root / ("print-ready" if review.get("use_print_ready") else "masters") / row["filename"]
        if path.is_file():
            theme = str(row.get("theme", "")).lower()
            item = (path, row.get("lettering_text") or ("__finished__" if row.get("has_permanent_lettering") else None), review.get("title") or row["subject"])
            if "christmas" in theme or "winter" in theme or "holiday" in theme:
                if ("christmas" in theme and "christmas" in keys) or ("winter" in theme and "winter" in keys):
                    assets["holiday"].append(item)
            else:
                assets["casual"].append(item); assets["evergreen"].append(item)
    return assets


def batch_plan(audience, config, count=BATCH_SIZE):
    return [category for category in DAILY_CATEGORIES for _ in range(5)]


def event_keys(day):
    from season import active_events, event_rows
    events = active_events(day)
    if not events:
        events = sorted((e for year in (day.year, day.year+1) for e in event_rows(year)
                         if e["day"] >= day.isoformat()), key=lambda e: e["day"])[:1]
    keys = [e["slug"] for e in events]
    if "winter-run" in keys: keys += ["christmas", "winter"]
    if "night-shift" in keys: keys += ["halloween"]
    return keys


def phrase_pools(audience, day, inbox):
    from generate_merch import EVERYDAY, COMEDY, PFG_EVERYDAY, HOLIDAY
    from merch_inbox import read_inbox
    phrases = json.loads(Path(__file__).with_name("linehaul_phrases.json").read_text())
    keys = event_keys(day)
    arts, incoming = read_inbox(inbox, audience, keys) if inbox else ({}, {})
    pools = {
        "holiday": [text for key in keys for _, text in phrases.get(key, [])] + [text for key in keys for text in HOLIDAY.get(key, [])],
        "casual": COMEDY + [text for _, text in phrases["everyday"]],
        "evergreen": (PFG_EVERYDAY + [text for _, text in phrases["pfg"]]) if audience == "pfg" else EVERYDAY,
    }
    if audience == "pfg":
        pools["holiday"] = [p for p in pools["holiday"] if "LINEHAUL" not in p.upper()]
    if "christmas" in keys:
        pools["holiday"] += ["MERRY CHRISTMAS / KEEP ON HAULING", "SANTA'S / FREIGHT CREW", "CHRISTMAS MILES / HOMEBOUND"]
    if not pools["holiday"]: pools["holiday"] = ["SEASONAL SHIFT / KEEP ROLLING"]
    # Owner input is preferred and each input remains reusable on subsequent dates.
    return {t: list(dict.fromkeys([*incoming.get(t, []), *pools[t]])) for t in THEME_COUNTS}, arts, incoming


def run_batch(api, audience, day, batch, out, config, assets, logo=None, manual=None, preview=False, category_only=None, inbox=None):
    if audience not in {"public", "pfg"}:
        raise ValueError("Choose public or pfg")
    pools, inbox_art, incoming = phrase_pools(audience, day, inbox)
    rng = random.Random(f"{audience}:{day}:{batch}")
    for theme, pool in pools.items():
        rng.shuffle(pool)
        preferred = list(dict.fromkeys(incoming.get(theme, [])))
        rng.shuffle(preferred)
        pools[theme] = preferred + [p for p in pool if p not in preferred]
    themes = [theme for theme, n in THEME_COUNTS.items() for _ in range(n)]
    random.Random(f"{audience}:{day}:{batch}:theme-plan").shuffle(themes)
    legacy = {t: list(assets.get(t, [])) for t in THEME_COUNTS} if isinstance(assets, dict) else {"casual":list(assets),"evergreen":list(assets),"holiday":[]}
    for group in legacy.values(): rng.shuffle(group)
    # Legacy library assets retain theme tags where available; unclassified art is evergreen.
    for theme in THEME_COUNTS:
        inbox_art.setdefault(theme, [])
        rng.shuffle(inbox_art[theme])
    cursors = defaultdict(int)
    out.mkdir(parents=True, exist_ok=True)
    products = {tag: p["id"] for p in api.products() for tag in (p.get("tags") or []) if tag.startswith("merch:simple-")}
    cats = [category_only] * BATCH_SIZE if category_only else ([manual["category"]] if manual else batch_plan(audience, config))
    if category_only and category_only not in GEAR and not (manual or {}).get("blueprint"):
        raise ValueError("Custom category requires a selected blueprint ID")
    report = {"audience": audience, "requested": len(cats), "created": 0, "existing": 0, "previewed": 0, "failures": [], "products": []}
    catalogs = {}
    for i, category in enumerate(cats):
        theme = themes[i % len(themes)]
        pick = cursors[theme]
        cursors[theme] += 1
        slot = f"merch:simple-{audience}-{day}-{batch}-{i+1:02d}"
        if slot in products and not preview:
            report["existing"] += 1
            report["products"].append({"slot": slot, "id": products[slot], "existing": True})
            continue
        try:
            cfg = dict(next((row for row in config if row.get("mode") == audience and row.get("category") == category), {}))
            if manual:
                # The clicked blueprint takes precedence over preconfigured references.
                cfg = {k: v for k, v in cfg.items() if k not in {"template", "blueprint", "provider", "position", "colors"}}
                cfg.update({k: v for k, v in manual.items() if v is not None and k in {"blueprint", "name"}})
            if category not in catalogs:
                catalogs[category] = resolve_blank(api, category, cfg)
            phrase = (manual or {}).get("phrase") or pools[theme][pick % len(pools[theme])]
            from merch_style import STYLES, choose_asset
            path, lettering, label = (None, None, None)
            style = STYLES[i % len(STYLES)]
            # On-demand test with an explicit blank prefers an actual owner upload, if available.
            if manual and not (manual or {}).get("phrase"):
                available = [t for t in THEME_COUNTS if inbox_art[t]]
                if available:
                    theme = available[0]; style = "image-only"
            owner_art = list(inbox_art[theme])
            if owner_art:
                shift = pick % len(owner_art); owner_art = owner_art[shift:] + owner_art[:shift]
            candidates = owner_art + (legacy[theme] if audience == "public" else [])
            if (manual or {}).get("phrase"):
                style = "text-only"
            chosen, style = choose_asset(style, candidates, rng)
            if chosen:
                path, lettering, label = chosen
                if style in ("finished", "image-only"): phrase = None
            image = compose(phrase, path, logo if audience == "pfg" and not path else None, style=style,
                            seed=f"{audience}:{day}:{batch}:{i}", category=category)
            png = out / f"{i+1:02d}-{category}.png"
            image.save(png, dpi=(300, 300))
            name = (manual or {}).get("name") or GEAR.get(category, GEAR["work-tees"])["name"]
            title = f"{(phrase or label or lettering).replace(' / ', ' ').title()} | {name}"
            if preview:
                fitted = placement(catalogs[category], image.size, "preview-only")
                report["previewed"] += 1
                report["products"].append({"slot": slot, "title": title, "artwork": png.name, "theme": theme, "style": style, "category": category,
                                           "placement": fitted["print_areas"]})
                continue
            upload_id = api.upload(png)
            fitted = placement(catalogs[category], image.size, upload_id)
            product = api.shop_request("POST", "products.json", json={
                "title": title, "description": f"{name} — {'PFG Crew Gear' if audience == 'pfg' else 'Linehaul Outfitters'}.",
                "tags": [audience, category, slot, "theme:" + theme, "style:" + style], "visible": False,
                **fitted})
            report["created"] += 1
            report["products"].append({"slot": slot, "id": product["id"], "title": title,
                                       "artwork": png.name, "theme": theme, "style": style, "category": category, "placement": fitted["print_areas"]})
        except Exception as error:
            report["failures"].append({"slot": slot, "category": category, "reason": str(error)})
        (out / "report.json").write_text(json.dumps(report, indent=2))
    (out / "report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    if report["created"] + report["existing"] + report["previewed"] != report["requested"]:
        raise RuntimeError("Merch batch incomplete; review report.json and rerun same job to resume")
    return report


def main(operation):
    from printify import Printify
    from linehaul_library import fetch_archive
    api = Printify()
    api.verify_api_shop()
    audience = "pfg" if operation == "pfg-drafts" else "public"
    started = os.getenv("LINEHAUL_RUN_CREATED_AT")
    day = (datetime.fromisoformat(started) if started else datetime.now(ZoneInfo("America/Los_Angeles"))).astimezone(ZoneInfo("America/Los_Angeles")).date()
    batch = "daily" if os.getenv("GITHUB_EVENT_NAME") == "schedule" else os.getenv("GITHUB_RUN_ID", "local")
    manual = None
    if operation in {"generate-blueprint", "test-draft", "verify-preview", "category-batch"}:
        audience = (os.getenv("AUDIENCE") or "public").lower()
        raw = os.getenv("BLUEPRINT_ID", "").strip()
        if raw and not raw.isdigit():
            raise ValueError("Blueprint ID must be numeric")
        category = (os.getenv("CATEGORY") or "work-tees").strip().lower()
        if not re.fullmatch(r"[a-z0-9-]{1,40}", category):
            raise ValueError("Invalid category")
        title = os.getenv("CUSTOM_TITLE", "").strip()
        # Older Blanks clients use work-tees as the default category for arbitrary IDs.
        low = title.lower()
        if category == "work-tees" and raw:
            for pattern, kind in ((r"tumbler|bottle", "tumblers"), (r"mug|cup", "mugs"),
                                  (r"pocket", "pocket-tees"), (r"hoodie|hooded", "hoodies"),
                                  (r"beanie", "beanies"), (r"hat|cap|visor", "hats"),
                                  (r"sticker", "stickers"), (r"long.sleeve", "long-sleeves")):
                if re.search(pattern, low):
                    category = kind
                    break
        if category not in GEAR and not raw:
            raise ValueError("Select a valid blank blueprint")
        if operation == "test-draft" and not raw:
            raise ValueError("Provide the actual blank blueprint ID for a single live test draft")
        if operation not in {"verify-preview", "category-batch"} or raw:
            manual = {"category": category, "blueprint": int(raw) if raw else None,
                      "name": title or None, "phrase": os.getenv("CUSTOM_SLOGAN", "").strip() or None}
    config = json.loads(os.getenv("MERCH_GEAR_CONFIG") or "[]")
    with TemporaryDirectory() as tmp:
        logo = None
        assets = []
        if audience == "pfg":
            logo = Path(tmp) / "pfg.png"
            logo.write_bytes(base64.b64decode(os.environ["PFG_LOGO_BASE64"], validate=True))
        elif audience == "public" and not (manual or {}).get("phrase"):
            library = os.getenv("LINEHAUL_ARTWORK_DIR")
            if not library and (os.getenv("LINEHAUL_ARTWORK_R2_OBJECT") or os.getenv("LINEHAUL_ARTWORK_ARCHIVE_URL")):
                obj = os.getenv("LINEHAUL_ARTWORK_R2_OBJECT")
                library = fetch_archive(os.getenv("LINEHAUL_ARTWORK_ARCHIVE_URL", ""),
                                        os.getenv("LINEHAUL_ARTWORK_ARCHIVE_SHA256", ""), Path(tmp),
                                        os.getenv("LINEHAUL_ARTWORK_ARCHIVE_TOKEN"),
                                        (os.getenv("LINEHAUL_ARTWORK_R2_ACCOUNT", ""), obj) if obj else None)
            if library:
                assets = approved_assets(library, day)
        from merch_inbox import fetch_inbox
        inbox = Path(tmp) / "inbox"
        inbox.mkdir()
        fetch_inbox(inbox)
        category_only = None
        if operation == "category-batch":
            category_only = category
        elif operation == "verify-preview" and os.getenv("MERCH_CATEGORY_ONLY") == "true":
            category_only = category
        run_batch(api, audience, day, batch, ROOT / "output" / audience, config, assets, logo, manual,
                  preview=operation == "verify-preview", category_only=category_only, inbox=inbox)
