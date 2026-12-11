"""Resolve and validate Linehaul placements before any Printify mutation."""

from collections import defaultdict
from copy import deepcopy
import math

from generate_merch import GEAR, surcharge
from linehaul_plan import GARMENTS
from linehaul_render import has_flat_panel, visible_bounds

QUERIED_BLUEPRINTS = {"pocket-tees", "beanies"}
APPAREL_SIZES = {"S", "M", "L", "XL", "2XL", "3XL", "4XL", "5XL", "XXL", "XXXL"}
PREFERRED = ("monster digital", "swiftpod", "printify choice", "spod", "district photo")
FULL_PRINT_DPI = 200  # Studio floor for full-size raster artwork, measured from actual source pixels.
FRONT_MARGIN = .04
FRONT_TOP_INSET = .025  # The provider's front print area already excludes the neckline.


def is_embroidery(placeholder):
    return "embroidery" in (placeholder["position"] + placeholder.get("decoration_method", "")).lower()


def position_rank(category, placeholder, configured):
    position = placeholder["position"].lower()
    if configured and position != configured.lower():
        return 0
    if category in {"hats", "beanies"}:
        return 3 if is_embroidery(placeholder) and ("front" in position or "center" in position) else 0
    if is_embroidery(placeholder):
        return 0
    if category == "pocket-tees":
        return {"pocket": 4, "above_pocket": 3, "right_chest": 2, "left_chest": 2}.get(position, 0)
    if configured and position in {"back", "back_dtg", "back_dtf"}:
        return 3
    return 3 if position in {"front", "front_dtg", "front_dtf"} else 0


def resolve(api, category, config):
    gear = GEAR[category]
    ref = api.shop_request("GET", f"products/{config['template']}.json") if config.get("template") else None
    blueprint = ref["blueprint_id"] if ref else config.get("blueprint") or gear.get("blueprint")
    if not blueprint and category in QUERIED_BLUEPRINTS:
        query = gear["query"]
        options = api.request("GET", "/catalog/blueprints.json")
        matches = [row for row in options if query in row["title"].lower()
                   and not any(term in row["title"].lower() for term in ("women", "baby", "youth", "kids"))]
        if matches:
            blueprint = matches[0]["id"]
    if not blueprint:
        raise ValueError(f"{category}: configured blueprint unavailable")
    base = f"/catalog/blueprints/{blueprint}/print_providers"
    providers = api.request("GET", base + ".json")
    provider_id = ref["print_provider_id"] if ref else config.get("provider")
    if provider_id is not None:
        providers = [provider for provider in providers if provider["id"] == provider_id]
    else:
        providers = sorted(providers, key=lambda provider: next(
            (index for index, name in enumerate(PREFERRED) if name in provider["title"].lower()), len(PREFERRED)))
    allowed_ids = None if not ref else {row["id"] for row in ref["variants"]
                                       if row.get("is_enabled") and row.get("is_available", True)}
    ref_positions = {} if not ref else {
        (variant_id, placeholder["position"]): placeholder["images"][0]
        for area in ref["print_areas"] for variant_id in area["variant_ids"]
        for placeholder in area["placeholders"] if len(placeholder["images"]) == 1
    }
    for provider in providers:
        source = api.request("GET", f"{base}/{provider['id']}/variants.json?show-out-of-stock=0")
        variants = []
        for row in source.get("variants", []):
            if allowed_ids is not None and row["id"] not in allowed_ids:
                continue
            options = row.get("options") or {}
            color = options.get("color", "").lower()
            if category != "stickers" and color not in config.get("colors", ["black", "navy", "charcoal"]):
                continue
            if category not in {"stickers", "hats", "beanies"} and options.get("size", "").upper() not in APPAREL_SIZES:
                continue
            candidates = [item for item in row.get("placeholders", [])
                          if item.get("width", 0) > 0 and item.get("height", 0) > 0
                          and (not ref or (row["id"], item["position"]) in ref_positions)]
            if not candidates:
                continue
            placeholder = max(candidates, key=lambda item: position_rank(category, item, config.get("position")))
            if not position_rank(category, placeholder, config.get("position")):
                continue
            variants.append({"id": row["id"], "price": gear["price"] + surcharge(row.get("title", "")),
                             "color": color, "placeholder": placeholder,
                             "reference": ref_positions.get((row["id"], placeholder["position"]))})
        if variants:
            return blueprint, provider["id"], variants
    raise ValueError(f"{category}: no configured variants with a compatible print position")


def print_area(category, design, image, available_width, catalog, contrast):
    blueprint, provider, configured = catalog
    variants, groups = [], defaultdict(list)
    bounds = visible_bounds(image)
    if bounds is None:
        raise ValueError("Artwork contains no sufficiently visible ink")
    if category != "stickers" and has_flat_panel(image, bounds):
        raise ValueError("Artwork has a large solid color panel")
    visible_width = (bounds[2] - bounds[0]) / image.width
    compact = category in {"pocket-tees", "hats", "beanies", "stickers"}
    resolution_floor = 300 if compact else FULL_PRINT_DPI
    for candidate in configured:
        color = candidate["color"]
        recommended = design.get("artwork", {}).get("colors", GARMENTS)
        if category == "stickers":
            if contrast["white"] < 2.1:
                continue
        elif color not in recommended or color not in GARMENTS or contrast[color] < 2.1:
            continue
        ph = candidate["placeholder"]
        ref = candidate["reference"]
        x, y = (ref.get("x", .5), ref.get("y", .5)) if ref else (.5, .5 if compact else .47)
        if ref and ref.get("angle", 0):
            continue
        # Printify uses the uploaded artwork's center and width. Fit both axes
        # before moving the ink toward the top of the printable field.
        height_at_full_width = ph["width"] * image.height / (ph["height"] * image.width)
        dpi_limit = available_width * 300 / (ph["width"] * resolution_floor)
        upper_front = not compact and ph["position"].lower() in {"front", "front_dtg", "front_dtf"}
        if upper_front:
            safe_width = 2 * (min(x, 1 - x) - FRONT_MARGIN)
            safe_height = (1 - FRONT_TOP_INSET - FRONT_MARGIN) / height_at_full_width
            scale = math.floor(min(safe_width, safe_height, dpi_limit) * 10000) / 10000
            printed_height = scale * height_at_full_width
            transparent_top = printed_height * bounds[1] / image.height
            # Align visible ink, while keeping transparent fringe inside the print area.
            y = max(0, FRONT_TOP_INSET - transparent_top) + printed_height / 2
        else:
            target = .88 if compact else .82
            safe_scale = min(2 * min(x, 1 - x), 2 * min(y, 1 - y) / height_at_full_width) * .94
            scale = math.floor(min(target, safe_scale, (ref or {}).get("scale", 1), dpi_limit) * 10000) / 10000
        # Measure the ink rather than the PNG margins, and reject weak placements.
        minimum = {"pocket-tees": .70, "hats": .58, "beanies": .58, "stickers": .34}.get(category, .58)
        if scale * visible_width < minimum:
            continue
        variants.append({"id": candidate["id"], "price": candidate["price"], "is_enabled": True})
        groups[(ph["position"], ph.get("decoration_method"), x, y, scale)].append(candidate["id"])
    if not variants:
        raise ValueError("Visible artwork cannot fill the print area at the minimum source resolution and contrast")
    areas = []
    for (position, method, x, y, scale), ids in groups.items():
        placeholder = {"position": position, "images": [{"x": x, "y": y, "scale": scale, "angle": 0}]}
        if method:
            placeholder["decoration_method"] = method
        areas.append({"variant_ids": ids, "placeholders": [placeholder]})
    return {"blueprint_id": blueprint, "print_provider_id": provider, "variants": variants, "print_areas": areas}


def with_upload(placement, upload_id):
    payload = deepcopy(placement)
    for area in payload["print_areas"]:
        area["placeholders"][0]["images"][0]["id"] = upload_id
    return payload
