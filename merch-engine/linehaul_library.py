"""Read the supplier manifest and validate print-ready PNGs against it."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import zipfile

from PIL import Image
import requests

from linehaul_plan import GARMENTS
from linehaul_render import validate_art

MANIFEST = "linehaul_outfitters_artwork_manifest.json"
THEMES = {"Everyday Trucking": "everyday", "Winter Trucking": "winter",
          "Christmas Trucking": "christmas"}
PRODUCT_PATTERNS = {
    "work-tees": r"(?<!pocket-print )(?<!left-chest )(?<!long-sleeve )\b(t-shirts?|tees)\b",
    "pocket-tees": r"pocket-print|left-chest",
    "long-sleeves": r"long-sleeve|thermal shirts?",
    "hoodies": r"hoodie",
    "stickers": r"sticker",
}
TOPICS = {
    "trucking": r"semi truck|semi tractor|linehaul tractor|cabover|day cab|sleeper semi",
    "diesel": r"diesel|turbocharger|piston",
    "coffee": r"coffee|diner",
    "workwear": r"wrenches|gloves|boots",
    "highway": r"highway|interstate|road map|flatbed",
    "winter": r"snow|ice|winter|blizzard|tire.chain",
    "christmas": r"christmas|santa|holiday|wreath|holly|pine boughs",
    "reefer": r"reefer|refrigerated",
    "doubles": r"double pup|twin linehaul|pup trailer|converter dolly",
    "cb": r"cb radio",
    "night": r"night|headlight|crescent moon|dusk",
    "mountain": r"mountain|peaks",
}
COLOR_ALIASES = {"black": "black", "navy": "navy", "midnight navy": "navy",
                 "charcoal": "charcoal", "dark charcoal": "charcoal",
                 "white": "white", "natural": "natural", "cream": "natural"}


def fetch_archive(url, expected_hash, destination, token=None, r2=None):
    """Fetch a pinned, private library archive into an ephemeral runner directory."""
    if not re.fullmatch(r"[a-fA-F0-9]{64}", expected_hash):
        raise ValueError("Set LINEHAUL_ARTWORK_ARCHIVE_SHA256 before enabling the batch")
    archive = destination / "library.zip"
    if r2:
        account, object_path = r2
        if not re.fullmatch(r"[a-f\d]{32}", account) or not re.fullmatch(r"[a-z0-9-]+/[A-Za-z0-9_./-]+\.zip", object_path):
            raise ValueError("Invalid Linehaul R2 account ID or object path")
        endpoint = f"https://{account}.r2.cloudflarestorage.com"
        subprocess.run(["aws", "--endpoint-url", endpoint, "--region", "auto", "s3", "cp",
                        f"s3://{object_path}", str(archive), "--only-show-errors"], check=True, timeout=240)
    else:
        if not url.startswith("https://"):
            raise ValueError("Configure a private R2 object or HTTPS artwork archive")
        headers = {"Authorization": "Bearer " + token} if token else {}
        try:
            with requests.get(url, stream=True, headers=headers, timeout=(10, 90)) as response, archive.open("wb") as output:
                if not response.ok:
                    raise RuntimeError(f"Artwork archive download returned HTTP {response.status_code}")
                size = 0
                for chunk in response.iter_content(1024 * 1024):
                    size += len(chunk)
                    if size > 1_000_000_000:
                        raise ValueError("Artwork archive exceeds 1 GB")
                    output.write(chunk)
        except requests.RequestException:
            raise RuntimeError("HTTPS artwork archive download failed") from None
    if archive.stat().st_size > 1_000_000_000:
        raise ValueError("Artwork archive exceeds 1 GB")
    with archive.open("rb") as payload:
        if hashlib.file_digest(payload, "sha256").hexdigest() != expected_hash.lower():
            raise ValueError("Artwork archive SHA-256 mismatch")
    with zipfile.ZipFile(archive) as content:
        members = [entry for entry in content.infolist() if not entry.is_dir()]
        if sum(entry.file_size for entry in members) > 1_000_000_000:
            raise ValueError("Uncompressed artwork archive exceeds 1 GB")
        names = set()
        for entry in members:
            name = entry.filename
            if name in names or not (name in {MANIFEST, "artwork-review.json", "drop-phrases.json"} or
                    re.fullmatch(r"(masters|print-ready)/[0-9]+_[a-z0-9_]+\.png", name)):
                raise ValueError(f"Invalid or duplicate artwork archive member: {name}")
            names.add(name)
            path = destination / name
            path.parent.mkdir(exist_ok=True)
            with content.open(entry) as source, path.open("wb") as target:
                shutil.copyfileobj(source, target)
    return destination


def read_manifest(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    rows = data["assets"]
    if data.get("brand") != "Linehaul Outfitters" or not isinstance(rows, list) or data.get("total_assets") != len(rows):
        raise ValueError("Invalid Linehaul manifest header or asset count")
    ids, filenames = set(), set()
    for entry in rows:
        art_id = entry["id"]
        filename = entry["filename"]
        if (type(art_id) is not int or art_id < 1 or not isinstance(filename, str)
                or not re.fullmatch(rf"{art_id:02d}_[a-z0-9_]+\.png", filename)
                or art_id in ids or filename in filenames):
            raise ValueError(f"Invalid or duplicate artwork ID/filename: {art_id!r} {filename!r}")
        ids.add(art_id)
        filenames.add(filename)
        for field in ("theme", "subject", "asset_type"):
            if not isinstance(entry[field], str) or not entry[field].strip():
                raise ValueError(f"Artwork {art_id}: invalid {field}")
        for field in ("recommended_products", "suitable_garment_colors"):
            if not isinstance(entry[field], list) or not entry[field] or not all(
                    isinstance(value, str) and value.strip() for value in entry[field]):
                raise ValueError(f"Artwork {art_id}: invalid {field}")
        lettering = entry["lettering_text"]
        if (type(entry["has_permanent_lettering"]) is not bool or
                entry["has_permanent_lettering"] != (isinstance(lettering, str) and bool(lettering.strip()))
                or (lettering is not None and not isinstance(lettering, str))):
            raise ValueError(f"Artwork {art_id}: inconsistent permanent lettering")
    return rows


def load_library(root, audience=None):
    if not root:
        return [], ["Artwork library is unavailable"]
    root = Path(root).resolve()
    rows = read_manifest(root / MANIFEST)
    audit_path = root / "artwork-review.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else {}
    library, warnings = [], []
    hashes = Counter()
    for row in rows:
        if audience is not None and row.get("audience") != audience:
            continue
        art_id = row["id"]
        review = audit.get(str(art_id), {})
        if review.get("exclude"):
            warnings.append(f"Artwork {art_id}: {review['exclude']}")
            continue
        filename = row["filename"]
        path = (root / "masters" / filename).resolve()
        if path.parent != root / "masters":
            raise ValueError(f"Artwork {art_id}: PNG must stay within masters/")
        if not path.is_file():
            warnings.append(f"Artwork {art_id}: missing {filename}")
            continue
        with path.open("rb") as source:
            source_hash = hashlib.file_digest(source, "sha256").hexdigest()
        if hashes[source_hash]:
            warnings.append(f"Artwork {art_id}: duplicate master pixels or file")
            continue
        hashes[source_hash] += 1
        # A reviewed transparency derivative may live separately from the untouched master.
        derivative = root / "print-ready" / filename
        printable = derivative if review.get("use_print_ready") else path
        try:
            with Image.open(printable) as image:
                if image.format != "PNG" or image.width * image.height < 640_000:
                    raise ValueError("expected a production-resolution PNG")
                validate_art(image)
                size = image.size
            with Image.open(path) as original:
                if size != original.size:
                    raise ValueError("print-ready derivative changed the master dimensions")
        except (OSError, ValueError) as error:
            warnings.append(f"Artwork {art_id}: {error}")
            continue
        lettering = review.get("lettering", row["lettering_text"]) or ""
        group = row["theme"]
        theme = THEMES.get(group, group.lower().replace(" ", "-"))
        products = " | ".join(row["recommended_products"]).lower()
        colors = {COLOR_ALIASES.get(color.lower(), color.lower()) for color in row["suitable_garment_colors"]}
        topics = set(review.get("topics", [topic for topic, expression in TOPICS.items()
                                          if re.search(expression, row["subject"], re.I)]))
        asset_type = row["asset_type"].lower()
        available_modes = ["premium"]
        if not lettering and "artwork-only" in asset_type:
            available_modes.append("hybrid")
        label = Path(filename).stem.split("_", 2)[-1].removesuffix("_brand").replace("_", " ").title()
        library.append({
            "id": str(art_id), "audience": row.get("audience"), "filename": filename, "path": printable, "master_sha256": source_hash,
            "label": review.get("title", label),
            "lettering": lettering, "seasons": [theme], "topics": topics,
            "brand_credit": review.get("brand_credit") is True,
            "modes": available_modes, "colors": colors & GARMENTS.keys(),
            "products": {category for category, pattern in PRODUCT_PATTERNS.items() if re.search(pattern, products)},
        })
    return library, warnings
