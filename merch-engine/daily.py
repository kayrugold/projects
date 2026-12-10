"""GitHub Actions entry point with a JSON-configured draft batch."""
import base64
import json
import os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import subprocess
import sys
from tempfile import TemporaryDirectory

from generate_merch import GEAR
from season import ROOT, current
from printify import Printify
from linehaul_batch import plan

ENGINE = ROOT / "merch-engine"


def run(script, args):
    subprocess.run([sys.executable,str(ENGINE/script),*args],check=True)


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
        day = datetime.now(ZoneInfo("America/Los_Angeles")).date()
        batch = os.getenv("GITHUB_RUN_ID", "local") if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch" else "daily"
        api = Printify()
        api.verify_api_shop()
        existing_products = list(api.products())
        used = [p.get("title", "").split(" | ")[0].upper() for p in existing_products if "public" in (p.get("tags") or []) and not any(t.startswith(f"merch:{day}-public-") and f"-{batch}-" in t for t in (p.get("tags") or []))]
        # Reuse provider, template and color configuration for public categories only.
        raw = os.getenv("MERCH_GEAR_CONFIG", "").strip()
        config = {e["category"]: e for e in json.loads(raw or "[]") if e.get("mode") == "public"}
        failures = []
        concepts = plan(day, batch, current(day), used)
        for i, concept in enumerate(concepts):
            category = concept["category"]
            entry = config.get(category, {})
            args = ["--submit", "--mode", "public", "--category", category,
                    "--date", str(day), "--custom-slogan", concept["phrase"],
                    "--linehaul-symbol", concept["symbol"], "--linehaul-layout", str(concept["layout"]),
                    "--design-slot", f"{batch}-{i:02d}"]
            for key in ("template", "provider", "blueprint", "position"):
                if key in entry:
                    args.extend(["--"+key, str(entry[key])])
            if entry.get("colors"):
                args.extend(["--colors", *entry["colors"]])
            try:
                run("generate_merch.py", args)
            except subprocess.CalledProcessError:
                failures.append(f"{category}: {concept['phrase']}")
                print(f"::warning::Draft failed: {failures[-1]}", file=sys.stderr)
        print(f"Linehaul batch: {len(concepts)-len(failures)}/{len(concepts)} submissions or existing drafts returned")
        if failures:
            run("sync_catalog.py", [])
            raise RuntimeError("Incomplete draft batch: " + "; ".join(failures))
    run("sync_catalog.py",[])


if __name__=="__main__":
    main()
