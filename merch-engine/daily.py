"""GitHub Actions entry point with a JSON-configured draft batch."""
import base64
import json
import os
from pathlib import Path
from datetime import date, datetime
import random
import re
from zoneinfo import ZoneInfo
import subprocess
import sys
from tempfile import TemporaryDirectory

from generate_merch import GEAR, PFG_EVERYDAY
from season import ROOT
from printify import Printify
from linehaul_library import fetch_archive
from linehaul_plan import custom_phrases, normalize
from linehaul_run import draft_batch

ENGINE = ROOT / "merch-engine"
PFG_CATEGORIES = ("work-tees", "hoodies", "hats", "stickers")
PFG_BATCH_TARGET = 25


def run(script, args):
    subprocess.run([sys.executable,str(ENGINE/script),*args],check=True)


def batch_date():
    pacific = ZoneInfo("America/Los_Angeles")
    started = os.getenv("LINEHAUL_RUN_CREATED_AT")
    return (datetime.fromisoformat(started).astimezone(pacific) if started else datetime.now(pacific)).date()


def pfg_plan(products, day, slot):
    used = {normalize(row["title"].split(" | ", 1)[0]) for row in products}
    slogans = [*PFG_EVERYDAY, *(text for _, text in custom_phrases().get("pfg", []))]
    random.Random(f"{day}:{slot}").shuffle(slogans)
    for category in PFG_CATEGORIES:
        tag_prefix = f"merch:{day}-pfg-{category}-"
        if any(tag.startswith(tag_prefix) and tag.endswith(f"-{slot}")
               for row in products for tag in row.get("tags") or ()):
            continue
        available = (slogan for slogan in slogans if normalize(slogan) not in used)
        if category == "hats":
            available = (slogan for slogan in available if max(map(len, slogan.split(" / "))) <= 12)
        slogan = next(available, None)
        if slogan is None:
            raise ValueError(f"No unused PFG slogan fits {category}")
        used.add(normalize(slogan))
        yield category, slogan


def pfg_plan_25(products, day, slot):
    """Plan 25 distinct drafts with stable numbered slots, reserving short phrases for hats."""
    used = {normalize(row["title"].split(" | ", 1)[0]) for row in products}
    tags = [tag for row in products for tag in row.get("tags") or ()]
    slogans = [*PFG_EVERYDAY, *(text for _, text in custom_phrases().get("pfg", []))]
    random.Random(f"{day}:{slot}").shuffle(slogans)
    categories = [PFG_CATEGORIES[i % len(PFG_CATEGORIES)] for i in range(PFG_BATCH_TARGET)]
    order = sorted(enumerate(categories, 1), key=lambda item: item[1] != "hats")
    for index, category in order:
        design_slot = f"{slot}-{index:02d}"
        prefix = f"merch:{day}-pfg-{category}-"
        if any(tag.startswith(prefix) and tag.endswith(f"-{design_slot}") for tag in tags):
            continue
        available = (text for text in slogans if normalize(text) not in used)
        if category == "hats":
            available = (text for text in available if max(map(len, text.split(" / "))) <= 12)
        slogan = next(available, None)
        if slogan is None:
            print(f"Skipping PFG {category} slot {index}: no unused compatible slogan.")
            continue
        used.add(normalize(slogan))
        yield category, slogan, design_slot


def pfg_batch():
    day = batch_date()
    resume = os.getenv("PFG_RESUME_RUN_ID", "")
    run_id = resume or os.environ["GITHUB_RUN_ID"]
    if not re.fullmatch(r"[1-9][0-9]*", run_id):
        raise ValueError("Expected a numeric PFG workflow run ID")
    slot = f"pfg-{run_id}"
    with TemporaryDirectory() as temporary:
        logo = Path(temporary) / "pfg_logo.png"
        logo.write_bytes(base64.b64decode(os.environ["PFG_LOGO_BASE64"], validate=True))
        api = Printify()
        api.verify_api_shop()
        products = [row for row in api.products() if "pfg" in (row.get("tags") or ())]
        tags = [tag for row in products for tag in row.get("tags") or ()
                if tag.startswith(f"merch:{day}-pfg-")]
        legacy = any(tag.endswith(f"-{slot}") for tag in tags)
        numbered = any(re.search(rf"-{re.escape(slot)}-[0-9]{{2}}$", tag) for tag in tags)
        if resume and not (legacy or numbered):
            raise ValueError("The original PFG run has no saved draft slots")
        plan = ([(category, slogan, slot) for category, slogan in pfg_plan(products, day, slot)]
                if legacy else list(pfg_plan_25(products, day, slot)))
        completed, failed = 0, []
        for category, slogan, design_slot in plan:
            try:
                run("generate_merch.py", ["--submit", "--mode", "pfg", "--category", category,
                                         "--custom-slogan", slogan, "--date", str(day), "--design-slot", design_slot,
                                         "--logo", str(logo), "--out", str(ROOT / "output" / "pfg")])
                completed += 1
            except subprocess.CalledProcessError:
                failed.append(design_slot)
        print(f"PFG batch submitted {completed} new drafts; {len(failed)} failed slots.")
        if failed:
            raise RuntimeError(f"Failed PFG slots: {', '.join(failed)}. Rerun the same job to resume.")


def main():
    operation = os.getenv("OPERATION") or "sync-only"
    if operation in {"drafts-and-sync", "pfg-drafts", "generate-blueprint", "verify-preview", "test-draft"}:
        from simple_merch import main as simple_main
        simple_main(operation)
        return
    if operation in {"approve", "withdraw"}:
        run("sync_catalog.py", ["--"+operation, os.environ["PRODUCT_ID"]])
        return
    if operation == "sync-only":
        run("sync_catalog.py", [])
        return
    raise ValueError("Unknown operation")


if __name__ == "__main__":
    main()
