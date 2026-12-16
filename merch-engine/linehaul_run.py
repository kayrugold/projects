"""Plan, render, review and optionally submit an unpublished Linehaul batch."""

import argparse
from collections import Counter
from datetime import date, datetime
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw
from requests import RequestException

from generate_merch import GEAR
from linehaul_library import load_library
from linehaul_plan import (GARMENTS, MODE_TARGETS, PROFILES, TARGETS, candidate_sets,
                           counts_for, design_key, digest, mode_targets, normalize, ranked, related_phrase, seasonal, drop_candidates, drop_theme_targets)
from linehaul_print import print_area, resolve, with_upload
from linehaul_proof import garment_proof
from linehaul_render import font, garment_contrast, render, visible_bounds
from printify import Printify
from season import ROOT, active_events

ARTWORK_REUSE_DAYS = 7


def example_catalog(category):
    width, height = {
        "work-tees": (3600, 4500), "pocket-tees": (900, 900),
        "long-sleeves": (3400, 4200), "hoodies": (3300, 3600), "hats": (1200, 480),
        "beanies": (1100, 430), "stickers": (1200, 1200),
    }[category]
    position = {"pocket-tees": "pocket", "hats": "front_embroidery",
                "beanies": "front_embroidery"}.get(category, "front")
    placeholder = {"position": position, "width": width, "height": height}
    return GEAR[category].get("blueprint"), None, [
        {"id": index, "price": GEAR[category]["price"], "color": color,
         "placeholder": placeholder, "reference": None}
        for index, color in enumerate(GARMENTS, 1)
    ]


def work_history(products, prefix, day=None, audience="public"):
    existing, used = {}, set()
    for product in products:
        tags = product.get("tags") or []
        if audience not in tags:
            continue
        slot = next((tag for tag in tags if tag.startswith(prefix)), None)
        if slot:
            if slot in existing and existing[slot]["id"] != product["id"]:
                raise RuntimeError(f"Multiple Printify products already use {slot}")
            existing[slot] = product
            continue
        created = product.get("created_at")
        try:
            recent_art = day is None or not created or (day - date.fromisoformat(created[:10])).days < ARTWORK_REUSE_DAYS
        except (TypeError, ValueError):
            recent_art = True
        for tag in tags:
            if tag.startswith(("lh-key:", "lh-pixels:", "lh-slogan:")) or (recent_art and tag.startswith("lh-master:")):
                used.add(tag.split(":", 1)[1])
        if not any(tag.startswith("lh-key:") for tag in tags):
            title = normalize(product.get("title", "").split(" | ")[0])
            if title:
                used.add(digest("slogan:" + title)[:24])
    return existing, used


def visual_key(image):
    rgba = image.convert("RGBA")
    rgba = Image.composite(rgba, Image.new("RGBA", rgba.size), rgba.getchannel("A").point(
        lambda alpha: 255 if alpha else 0))
    raw = f"{rgba.width}x{rgba.height}:".encode() + rgba.tobytes()
    return hashlib.sha256(raw).hexdigest()


def write_json(path, payload):
    staging = path.with_suffix(".tmp")
    staging.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    staging.replace(path)


def review_fingerprint(rows):
    fields = ("category", "mode", "theme", "artwork_id", "slogan", "layout", "font", "palette", "title")
    identity = [[*(row[field] for field in fields), row.get("proof_geometry"),
                 next((tag for tag in row["tags"] if tag.startswith("lh-master:")), "")]
                for row in rows]
    return digest(json.dumps(identity, ensure_ascii=False, separators=(",", ":")))


def submit(api, result, existing):
    tags = result["tags"]
    slot = tags[2]
    if existing:
        # The previous draft may have been edited, approved or published by the owner.
        if tags[3] not in (existing.get("tags") or []):
            raise RuntimeError(f"Saved draft {existing['id']} already occupies {slot} with a different design")
        return existing["id"]
    payload = with_upload(result["placement"], api.upload(Path(result["art"])))
    payload.update(title=result["title"], description=result["description"], tags=tags, visible=False)
    try:
        product = api.shop_request("POST", "products.json", json=payload)
    except (RequestException, RuntimeError):
        # An interrupted POST may have succeeded. Reconcile by its unique tag
        # before the workflow can resume; blindly resending can create drafts twice.
        matching = [row for row in api.products() if slot in (row.get("tags") or [])]
        if len(matching) != 1 or tags[3] not in (matching[0].get("tags") or []):
            raise
        product = matching[0]
    return product["id"]


def record_submission(api, result, prior, failures):
    slot = result["tags"][2]
    try:
        result["product_id"] = submit(api, result, prior.get(slot))
    except (RequestException, RuntimeError, KeyError) as error:
        failures.append({"category": result["category"], "slot": slot, "reason": str(error)})


def contact_sheet(results, out):
    if not results:
        return
    tile_width, tile_height = 384, 324
    sheet = Image.new("RGB", (tile_width * 5, tile_height * ((len(results)+4)//5)), "#eae5d9")
    draw = ImageDraw.Draw(sheet)
    for index, row in enumerate(results):
        left, top = tile_width * (index % 5), tile_height * (index // 5)
        with Image.open(row["proof"]) as proof:
            proof.thumbnail((tile_width - 16, 247), Image.Resampling.LANCZOS)
            sheet.paste(proof, (left + (tile_width-proof.width)//2, top+8))
        draw.text((left+10, top+264), f"{row['category']} · {row['mode']} · {row['garment']}",
                  fill="#293239", font=font("condensed", 18))
        draw.text((left+10, top+289), row["title"].split(" | ")[0][:45],
                  fill="#293239", font=font("condensed", 17))
    sheet.save(out / "contact-sheet.jpg", quality=92)
    items = []
    for row in results:
        title = escape(row["title"])
        proof = escape(Path(row["proof"]).name)
        artwork = escape(Path(row["art"]).name)
        items.append(f'<li><a href="{artwork}"><img loading="lazy" src="{proof}" alt="{title}"></a>'
                     f'<p>{title}</p><small>{escape(row["mode"])} · {escape(row["garment"])}</small></li>')
    document = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Linehaul Outfitters review</title>
<style>body{background:#f2eee5;color:#27323a;margin:2rem auto;padding:0 1rem;max-width:1280px;font:16px system-ui}
ul{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:1.2rem;list-style:none;padding:0}
img{display:block;width:100%} p{margin:.6rem 0 .2rem}small{color:#4a5660}a{color:inherit}</style>
<h1>Linehaul Outfitters review</h1><p>Garment placement estimates from the selected Printify print areas.</p>
<a href="contact-sheet.jpg">Contact sheet</a><ul>"""
    (out / "index.html").write_text(document + "\n".join(items) + "</ul></html>\n", encoding="utf-8")


def draft_batch(day, batch, out, artwork=None, api=None, config=None, weights=None, make_drafts=False, history=(),
                approved_fingerprint=None, audience="public", drop_phrases=None):
    if not re.fullmatch(r"[a-zA-Z0-9-]{1,30}", batch):
        raise ValueError("Batch ID must contain up to 30 letters, numbers or hyphens")
    if audience not in {"public", "pfg"}:
        raise ValueError("Unknown audience")
    drop = drop_phrases is not None
    library, warnings = load_library(artwork, audience if drop else None)
    prefix = f"merch:drop-{audience}-{day}-{batch}-" if drop else f"merch:lh2-{day}-{batch}-"
    products = [*history, *(api.products() if api else [])]
    prior, excluded = work_history(products, prefix, day, audience)
    prior_ids = {row["id"] for row in prior.values()}
    slogans = {normalize(row.get("title", "").split(" | ")[0]) for row in products
               if audience in (row.get("tags") or []) and row.get("id") not in prior_ids}
    config = config or {}
    modes = mode_targets(weights if weights is not None else MODE_TARGETS)
    themes = seasonal(day)
    holiday_slugs = {event["slug"] for event in active_events(day)}
    if drop:
        modes = {"native": 9, "hybrid": 16, "premium": 0}
        themes = drop_theme_targets(day, audience)
        candidates = drop_candidates(day, batch, audience, library, drop_phrases)
    else:
        candidates = candidate_sets(day, batch, library)
    out.mkdir(parents=True, exist_ok=True)
    results, skipped, failures = [], [], []
    order = ("hats", "beanies", "pocket-tees", "stickers", "long-sleeves", "hoodies", "work-tees")
    for category in order:
        rejected = {}
        try:
            catalog = resolve(api, category, config.get(category, {})) if api else example_catalog(category)
        except (RequestException, RuntimeError, ValueError) as error:
            skipped.append({"category": category, "count": TARGETS[category], "reason": str(error)})
            continue
        for index in range(1, TARGETS[category] + 1):
            slot = f"{prefix}{category}-{index}"
            counts = counts_for(results)
            eligible_themes = {key: target for key, target in themes.items() if counts["theme"][key] < target} if drop else themes
            options = ranked(candidates, category, modes, eligible_themes, counts, excluded)
            if drop and category in {"hoodies", "work-tees", "long-sleeves"}:
                # Prioritize the supplied artwork plus lettering on full chest products.
                options.sort(key=lambda design: design["mode"] != "hybrid")
            reason = "No unused compatible concept"
            if saved := prior.get(slot):
                key = next((tag.removeprefix("lh-key:") for tag in saved["tags"] if tag.startswith("lh-key:")), "")
                options = [design for design in options if design_key(design) == key]
                if not options:
                    reason = f"Existing draft {saved['id']} is already assigned to this slot"
            for design in options:
                style = (design_key(design), design["layout"], design["font"], design["palette"])
                if style in rejected:
                    reason = rejected[style]
                    continue
                asset = design.get("artwork")
                phrase = design["slogan"]
                normalized_phrase = normalize(phrase)
                slogan_key = digest("slogan:" + normalized_phrase)[:24] if phrase else ""
                source_key = asset["master_sha256"][:24] if asset else ""
                if (slogan_key and slogan_key in excluded) or (source_key and source_key in excluded):
                    continue
                if phrase and any(related_phrase(normalized_phrase, old) for old in slogans):
                    continue
                try:
                    if asset:
                        with Image.open(asset["path"]) as master:
                            ink, available_width = render(design, PROFILES[category], master)
                    else:
                        ink, available_width = render(design, PROFILES[category])
                    contrast = {color: garment_contrast(ink, value) for color, value in GARMENTS.items()}
                    placement = print_area(category, design, ink, available_width, catalog, contrast)
                except ValueError as error:
                    reason = str(error)
                    rejected[style] = reason
                    continue
                art_hash = visual_key(ink)
                if art_hash[:24] in excluded:
                    reason = "Final artwork duplicates a prior design"
                    continue
                enabled = {row["id"] for row in placement["variants"]}
                available = {row["color"]: row["id"] for row in catalog[2] if row["id"] in enabled}
                blank = sorted(available)[len(results) % len(available)]
                representative = "black" if category == "stickers" else blank
                preview_id = available[blank]
                preview_layer = next(area["placeholders"][0]["images"][0]
                                     for area in placement["print_areas"] if preview_id in area["variant_ids"])
                placeholder = next(row["placeholder"] for row in catalog[2] if row["id"] == preview_id)
                bounds = visible_bounds(ink)
                visible_ratio = preview_layer["scale"] * (bounds[2] - bounds[0]) / ink.width
                label = phrase.replace(" / ", " ") or asset["lettering"].replace(" / ", " ") or asset["label"]
                gear = GEAR[category]
                key = design_key(design)
                tags = [audience, category, slot, f"lh-key:{key}", f"lh-pixels:{art_hash[:24]}",
                        f"lh-style:{design['mode']}/{design['layout']}/{design['font']}/{design['palette']}"]
                if source_key:
                    tags.extend([f"lh-art:{asset['id']}", f"lh-master:{source_key}"])
                if slogan_key:
                    tags.append(f"lh-slogan:{slogan_key}")
                if drop:
                    tags.append("theme:" + design["theme"])
                    if design["theme"] == "holiday":
                        tags.append("holiday")
                elif design["theme"] == "christmas":
                    tags.extend(("holiday", "winter-run"))
                elif design["theme"] in holiday_slugs:
                    tags.extend(("holiday", design["theme"]))
                result = {
                    **{field: value for field, value in design.items() if field != "artwork"},
                    "category": category, "artwork_id": asset["id"] if asset else None,
                    "final_sha256": art_hash, "source_width_equivalent_px": available_width,
                    "title": f"{label} | {gear['name']}", "description": gear["copy"],
                    "tags": tags, "placement": placement, "garment": representative,
                    "proof_geometry": [placement["blueprint_id"], placement["print_provider_id"], placeholder["position"],
                                       round(preview_layer["x"], 2), round(preview_layer["y"], 2), round(visible_ratio, 2)],
                    "visible_width_percent": round(100 * visible_ratio),
                    "contrast": {color: round(value, 2) for color, value in contrast.items()},
                }
                png = out / f"{category}-{index:02d}.png"
                ink.save(png, dpi=(300, 300), compress_level=2)
                result["art"] = str(png)
                proof = out / f"{category}-{index:02d}-proof.webp"
                garment_proof(ink, category, representative, placeholder, preview_layer, (960, 720)).save(proof, quality=90)
                result["proof"] = str(proof)
                excluded.update([key, art_hash[:24], slogan_key, source_key])
                if phrase:
                    slogans.add(normalized_phrase)
                if make_drafts and not approved_fingerprint:
                    record_submission(api, result, prior, failures)
                results.append(result)
                write_json(out / "drafts.json", results)
                break
            else:
                skipped.append({"category": category, "count": 1, "reason": reason})
    fingerprint = review_fingerprint(results)
    contact_sheet(results, out)
    if make_drafts and approved_fingerprint:
        if fingerprint != approved_fingerprint:
            failures.append({"reason": "The planned designs differ from the approved preview batch"})
        else:
            for result in results:
                record_submission(api, result, prior, failures)
                write_json(out / "drafts.json", results)
    report = {"date": str(day), "batch": batch, "audience": audience, "catalog": "Printify" if api else "representative",
              "requested": {"category": TARGETS, "mode": modes, "theme": themes},
              "rendered": len(results), "submitted_or_existing": sum("product_id" in row for row in results),
              "actual": counts_for(results), "library_warnings": warnings, "skipped": skipped, "failures": failures,
              "review_fingerprint": fingerprint}
    write_json(out / "report.json", report)
    print(json.dumps(report, indent=2))
    return report, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, default=datetime.now(ZoneInfo("America/Los_Angeles")).date())
    parser.add_argument("--batch", default="local")
    parser.add_argument("--out", type=Path, default=ROOT / "output" / "linehaul")
    parser.add_argument("--artwork", type=Path, default=os.getenv("LINEHAUL_ARTWORK_DIR") or None)
    parser.add_argument("--live-catalog", action="store_true")
    args = parser.parse_args()
    api = Printify() if args.live_catalog else None
    if api:
        api.verify_api_shop()
    raw_config = json.loads(os.getenv("MERCH_GEAR_CONFIG") or "[]")
    config = {row["category"]: row for row in raw_config if row["mode"] == "public"}
    draft_batch(args.date, args.batch, args.out, args.artwork, api, config,
                json.loads(os.getenv("LINEHAUL_MODE_WEIGHTS") or "null"))


if __name__ == "__main__":
    main()
