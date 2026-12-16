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
    scheduled = os.getenv('GITHUB_EVENT_NAME') == 'schedule' and not resume
    run_id = 'daily' if scheduled else (resume or os.environ['GITHUB_RUN_ID'])
    if not scheduled and not re.fullmatch(r"[1-9][0-9]*", run_id):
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
        # Existing slots count even when a rerun has no new work.
        saved = {tag for row in api.products() for tag in row.get("tags") or []
                 if tag.startswith(f"merch:{day}-pfg-") and (tag.endswith(f"-{slot}") if legacy else re.search(rf"-{re.escape(slot)}-[0-9]{{2}}$", tag))}
        target = len(PFG_CATEGORIES) if legacy else PFG_BATCH_TARGET
        if len(saved) < target:
            raise RuntimeError(f"PFG SHORTFALL: {len(saved)}/{target} saved draft slots; add unused compatible phrases.")


def drop_batch(audience):
    """Use the currently pinned owner-provided inbox archive, not the legacy art pool."""
    settings = json.loads(os.environ["MERCH_DROP_ARCHIVE"])
    day = batch_date()
    batch = os.getenv("GITHUB_RUN_ID", "local") if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch" else "daily"
    api = Printify()
    api.verify_api_shop()
    raw = json.loads(os.getenv("MERCH_GEAR_CONFIG") or "[]")
    config = {row["category"]: row for row in raw if row.get("mode") == audience}
    with TemporaryDirectory() as temporary:
        library = fetch_archive("", settings["sha256"], Path(temporary), r2=(
            os.environ["LINEHAUL_ARTWORK_R2_ACCOUNT"], settings["object"]))
        phrases = json.loads((Path(library) / "drop-phrases.json").read_text(encoding="utf-8"))
        report, _ = draft_batch(day, batch, ROOT / "output" / ("drop-" + audience), library,
                                api, config, make_drafts=True, audience=audience, drop_phrases=phrases[audience])
    prefix = f"merch:drop-{audience}-{day}-{batch}-"
    slots = {tag for row in api.products() if audience in (row.get("tags") or [])
             for tag in row.get("tags") or [] if tag.startswith(prefix)}
    if report["failures"] or len(slots) < 25:
        raise RuntimeError(f"{audience.upper()} INBOX SHORTFALL: {len(slots)}/25 saved draft slots. See report.json.")


def main():
    operation=os.getenv("OPERATION") or ("balanced-drafts" if os.getenv("GITHUB_EVENT_NAME") == "schedule" else "drafts-and-sync")
    if operation == "balanced-drafts":
        # Run both independently, even if one audience falls short.
        issues = []
        for action in ("drafts-and-sync", "pfg-drafts"):
            try:
                os.environ["OPERATION"] = action
                main()
            except Exception as error:
                print(f"{action}: {error}", file=sys.stderr)
                issues.append(action)
        if issues:
            raise RuntimeError("Incomplete balanced merch batch: " + ", ".join(issues))
        return
    if (os.getenv("MERCH_DROP_ARCHIVE") and operation in {"drafts-and-sync", "pfg-drafts"}
            and not os.getenv("LINEHAUL_REVIEWED_BATCH") and not os.getenv("PFG_RESUME_RUN_ID")):
        try:
            drop_batch("pfg" if operation == "pfg-drafts" else "public")
        finally:
            run("sync_catalog.py", [])
        return
    if operation in {"approve","withdraw"}:
        run("sync_catalog.py",["--"+operation,os.environ["PRODUCT_ID"]])
        return
    if operation == "pfg-drafts":
        pfg_batch()
        run("sync_catalog.py", [])
        return
    if operation=="generate-blueprint":
        bp=(os.environ.get("BLUEPRINT_ID") or "").strip()
        mode=(os.environ.get("AUDIENCE") or "public").strip().lower()
        cat=(os.environ.get("CATEGORY") or "work-tees").strip().lower()
        if cat not in GEAR:
            raise ValueError("Unsupported print profile: " + cat)
        if (bp and not bp.isdigit()) or mode not in {"public","pfg"}:
            raise ValueError("Provide numeric BLUEPRINT_ID (optional) and audience (public or pfg)")
        with TemporaryDirectory() as tmp:
            args=["--submit","--mode",mode,"--category",cat]
            if manual_run := os.getenv("GITHUB_RUN_ID"):
                args.extend(["--design-slot", "manual-" + manual_run])
            if bp:
                args.extend(["--blueprint",bp])
            custom_title=(os.environ.get("CUSTOM_TITLE") or "").strip()
            if custom_title:
                args.extend(["--custom-title",custom_title[:80]])
            custom_slogan=(os.environ.get("CUSTOM_SLOGAN") or "").strip()
            if custom_slogan:
                args.extend(["--custom-slogan",custom_slogan[:90]])
            if mode=="pfg":
                logo=Path(tmp)/"pfg_logo.png"
                logo.write_bytes(base64.b64decode(os.environ["PFG_LOGO_BASE64"],validate=True))
                args.extend(["--logo",str(logo)])
            run("generate_merch.py",args)
        run("sync_catalog.py",[])
        return
    if operation not in {"drafts-and-sync","sync-only"}:
        raise ValueError("Unknown operation")
    if operation=="drafts-and-sync":
        day = batch_date()
        batch = os.getenv("GITHUB_RUN_ID", "local") if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch" else "daily"
        approved_fingerprint = None
        if approved := os.getenv("LINEHAUL_REVIEWED_BATCH"):
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}/[a-zA-Z0-9-]{1,30}/[a-f0-9]{64}", approved):
                raise ValueError("Reviewed batch needs date, seed and fingerprint from the preview report")
            reviewed_day, batch, approved_fingerprint = approved.split("/")
            day = date.fromisoformat(reviewed_day)
        api = Printify()
        api.verify_api_shop()
        raw = os.getenv("MERCH_GEAR_CONFIG", "").strip()
        config = {row["category"]: row for row in json.loads(raw or "[]") if row.get("mode") == "public"}
        weights = json.loads(os.getenv("LINEHAUL_MODE_WEIGHTS") or "null")
        with TemporaryDirectory() as temporary:
            library = os.getenv("LINEHAUL_ARTWORK_DIR")
            if not library:
                r2_object = os.getenv("LINEHAUL_ARTWORK_R2_OBJECT")
                library = fetch_archive(os.getenv("LINEHAUL_ARTWORK_ARCHIVE_URL", ""),
                                        os.getenv("LINEHAUL_ARTWORK_ARCHIVE_SHA256", ""),
                                        Path(temporary), os.getenv("LINEHAUL_ARTWORK_ARCHIVE_TOKEN"),
                                        (os.getenv("LINEHAUL_ARTWORK_R2_ACCOUNT", ""), r2_object)
                                        if r2_object else None)
            report, _ = draft_batch(day, batch, ROOT / "output" / "linehaul", library,
                                    api, config, weights, make_drafts=True, approved_fingerprint=approved_fingerprint)
        # A successful Python exit does not mean the planned products exist.
        expected = sum(report["requested"]["category"].values())
        saved = {tag for row in api.products() if "public" in (row.get("tags") or [])
                 for tag in row.get("tags") or [] if tag.startswith(f"merch:lh2-{day}-{batch}-")}
        if report["failures"] or len(saved) < expected:
            run("sync_catalog.py", [])
            raise RuntimeError(f"PUBLIC SHORTFALL: {len(saved)}/{expected} saved slots. See report.json for skipped slots and failures.")
    run("sync_catalog.py",[])


if __name__=="__main__":
    main()
