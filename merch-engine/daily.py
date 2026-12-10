"""GitHub Actions entry point with a JSON-configured draft batch."""
import base64
import json
import os
from pathlib import Path
from datetime import date, datetime
import re
from zoneinfo import ZoneInfo
import subprocess
import sys
from tempfile import TemporaryDirectory

from generate_merch import GEAR
from season import ROOT
from printify import Printify
from linehaul_library import fetch_archive
from linehaul_run import draft_batch

ENGINE = ROOT / "merch-engine"


def run(script, args):
    subprocess.run([sys.executable,str(ENGINE/script),*args],check=True)


def batch_date():
    pacific = ZoneInfo("America/Los_Angeles")
    started = os.getenv("LINEHAUL_RUN_CREATED_AT")
    return (datetime.fromisoformat(started).astimezone(pacific) if started else datetime.now(pacific)).date()


def main():
    operation=os.getenv("OPERATION") or "drafts-and-sync"
    if operation in {"approve","withdraw"}:
        run("sync_catalog.py",["--"+operation,os.environ["PRODUCT_ID"]])
        return
    if operation=="generate-blueprint":
        bp=(os.environ.get("BLUEPRINT_ID") or "").strip()
        mode=(os.environ.get("AUDIENCE") or "public").strip().lower()
        cat=(os.environ.get("CATEGORY") or "work-tees").strip().lower()
        if cat not in GEAR:
            cat="work-tees"
        if (bp and not bp.isdigit()) or mode not in {"public","pfg"} or cat == "tumblers":
            raise ValueError("Provide numeric BLUEPRINT_ID (optional) and audience (public, pfg, or cargo)")
        with TemporaryDirectory() as tmp:
            args=["--submit","--mode",mode,"--category",cat]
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
        if report["failures"]:
            run("sync_catalog.py", [])
            raise RuntimeError("One or more Printify drafts failed. See the batch report and rerun the same job.")
    run("sync_catalog.py",[])


if __name__=="__main__":
    main()
