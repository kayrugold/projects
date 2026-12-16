"""Pack a Windows/local owner artwork inbox for the private merch R2 library.

Run --init once, then save transparent PNGs and one phrase per line in phrases.txt.
Use --upload only after the new workflow is merged and your local AWS and gh CLIs
are authenticated. No Printify products are created here.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile
from PIL import Image

AUDIENCES = {"linehaul": "public", "pfg": "pfg"}
MANIFEST = "linehaul_outfitters_artwork_manifest.json"


def init(root):
    for brand in AUDIENCES:
        for group in ("casual", "evergreen", "holiday/christmas", "holiday/new-year"):
            folder = root / brand / group
            folder.mkdir(parents=True, exist_ok=True)
            phrase_file = folder / "phrases.txt"
            if not phrase_file.exists():
                phrase_file.write_text("", encoding="utf-8")


def groups(root):
    for brand, audience in AUDIENCES.items():
        for theme in ("casual", "evergreen"):
            yield audience, theme, root / brand / theme
        holidays = root / brand / "holiday"
        if holidays.exists():
            for event in sorted(holidays.iterdir()):
                if event.is_dir() and re.fullmatch(r"[a-z0-9-]+", event.name):
                    yield audience, "holiday/" + event.name, event


def pack(root, output):
    phrases = {audience: {} for audience in AUDIENCES.values()}
    rows, originals, seen = [], [], set()
    output.parent.mkdir(parents=True, exist_ok=True)
    for audience, theme, folder in groups(root):
        if not folder.is_dir():
            continue
        phrase_file = folder / "phrases.txt"
        text = phrase_file.read_text(encoding="utf-8-sig").splitlines() if phrase_file.exists() else []
        clean = list(dict.fromkeys(" / ".join(part.strip() for part in line.upper().split("/") if part.strip())
                     for line in text if line.strip() and not line.lstrip().startswith("#")))
        if any(not phrase or len(phrase) > 90 or len(phrase.split(" / ")) > 3 for phrase in clean):
            raise ValueError(f"Invalid phrase in {phrase_file}; use 1–3 lines and max 90 characters.")
        phrases[audience][theme] = clean
        for file in sorted(folder.iterdir()):
            if not file.is_file() or file.suffix.lower() != ".png":
                continue
            with Image.open(file) as image:
                if image.format != "PNG" or image.width * image.height < 640_000:
                    raise ValueError(f"Expected a full-resolution transparent PNG: {file}")
                alpha = image.convert("RGBA").getchannel("A")
                low, high = alpha.getextrema()
                if low == 255 or high == 0:
                    raise ValueError(f"No transparency or visible artwork: {file}")
            fingerprint = hashlib.sha256(file.read_bytes()).hexdigest()
            key = (audience, fingerprint)
            if key in seen:
                continue
            seen.add(key)
            art_id = int(hashlib.sha256((audience + ":" + fingerprint).encode()).hexdigest()[:14], 16)
            filename = f"{art_id:02d}_art.png"
            rows.append({"id": art_id, "filename": filename, "audience": audience, "theme": theme,
                         "subject": file.stem.replace("_", " "), "asset_type": "Reusable Artwork-Only",
                         "recommended_products": ["T-shirts", "Long-sleeve shirts", "Hoodies", "Stickers"],
                         "suitable_garment_colors": ["black", "navy", "charcoal", "white", "natural"],
                         "has_permanent_lettering": False, "lettering_text": None})
            originals.append((file, "masters/" + filename))
    if any(not any(phrases[audience].values()) for audience in AUDIENCES.values()):
        raise ValueError("Put phrases in both Linehaul and PFG folders first.")
    if any(not any(row["audience"] == audience for row in rows) for audience in AUDIENCES.values()):
        raise ValueError("Put at least one transparent PNG in both Linehaul and PFG folders first.")
    temporary = output.with_suffix(".tmp")
    with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST, json.dumps({"brand": "Linehaul Outfitters", "total_assets": len(rows), "assets": rows}, indent=2))
        archive.writestr("drop-phrases.json", json.dumps(phrases, indent=2))
        for source, name in originals:
            archive.write(source, name)
    temporary.replace(output)
    with output.open("rb") as source:
        checksum = hashlib.file_digest(source, "sha256").hexdigest()
    print(f"Packed {len(rows)} transparent PNGs, {sum(len(p) for groups in phrases.values() for p in groups.values())} phrases. SHA256: {checksum}")
    return checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--upload", action="store_true")
    parser.add_argument("--account", help="Cloudflare R2 account ID")
    parser.add_argument("--bucket", default="linehaul-artwork")
    args = parser.parse_args()
    if args.init:
        init(args.folder)
        print(f"Created artwork inbox in {args.folder}")
        return
    output = args.output or args.folder / "merch-inbox.zip"
    checksum = pack(args.folder, output)
    if args.upload:
        if not re.fullmatch(r"[a-f0-9]{32}", args.account or "") or not re.fullmatch(r"[a-z0-9-]+", args.bucket):
            parser.error("--upload requires the existing R2 account ID and private bucket name")
        key = f"merch-inbox/{checksum}.zip"
        endpoint = f"https://{args.account}.r2.cloudflarestorage.com"
        subprocess.run(["aws", "--endpoint-url", endpoint, "--region", "auto", "s3", "cp", str(output),
                        f"s3://{args.bucket}/{key}", "--only-show-errors"], check=True)
        # Only advance the active pointer after uploading the immutable archive.
        subprocess.run(["gh", "variable", "set", "MERCH_DROP_ARCHIVE", "--repo", "kayrugold/projects",
                        "--body", json.dumps({"object": f"{args.bucket}/{key}", "sha256": checksum})], check=True)
        print("Private inbox pointer updated. The next draft workflow can use it.")


if __name__ == "__main__":
    main()
