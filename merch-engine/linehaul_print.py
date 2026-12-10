"""Resolve and validate Linehaul placements before any Printify mutation."""

from collections import defaultdict
from copy import deepcopy
import math

from generate_merch import GEAR, surcharge
from linehaul_plan import GARMENTS

QUERIED_BLUEPRINTS = {"pocket-tees", "beanies"}
APPAREL_SIZES = {"S", "M", "L", "XL", "2XL", "3XL", "4XL", "5XL", "XXL", "XXXL"}
PREFERRED = ("monster digital", "swiftpod", "printify choice", "spod", "district photo")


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
        if position == "back" or position.startswith("back_"):
            return 2
        if "right" in position and ("chest" in position or "front" in position):
            return 3
        return 0
    if position == configured:
        return 3
    return 3 if position == "front" else 2 if position.startswith("front_") else 0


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
    for candidate in configured:
        color = candidate["color"]
        recommended = design.get("artwork", {}).get("colors", GARMENTS)
        if category != "stickers" and (color not in recommended or color not in GARMENTS or contrast[color] < 2.1):
            continue
        ph = candidate["placeholder"]
        ref = candidate["reference"]
        x, y = (ref.get("x", .5), ref.get("y", .5)) if ref else (.5, .5)
        if ref and ref.get("angle", 0):
            continue
        # Printify scale is relative to the placeholder width. Derive it from
        # both axes to avoid clipping tall designs in shallow areas.
        pocket_back = category == "pocket-tees" and ph["position"].startswith("back")
        target = .42 if pocket_back else .88
        if design["layout"] == "road-stripes" and category != "stickers":
            target = min(target, .62)
        safe_scale = min(2 * min(x, 1 - x), 2 * min(y, 1 - y) * ph["height"] *
                         image.width / (ph["width"] * image.height)) * .94
        scale = math.floor(min(target, safe_scale, (ref or {}).get("scale", 1),
                               available_width / ph["width"]) * 10000) / 10000
        # Size the composition to the target before checking real source pixels.
        # Upsampled PNGs get no extra credit from the output canvas.
        minimum = .22 if category == "pocket-tees" else .34
        if scale < minimum or available_width < math.ceil(scale * ph["width"]):
            continue
        variants.append({"id": candidate["id"], "price": candidate["price"], "is_enabled": True})
        groups[(ph["position"], ph.get("decoration_method"), x, y, scale)].append(candidate["id"])
    if not variants:
        raise ValueError("No compatible variants after print resolution, placement and contrast checks")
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
