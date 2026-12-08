"""GitHub Actions entry point with a JSON-configured draft batch."""
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from generate_merch import GEAR
from season import ROOT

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
        if (bp and not bp.isdigit()) or mode not in {"public","pfg","cargo"}:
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
        raw_config=(os.environ.get("MERCH_GEAR_CONFIG") or "").strip()
        if raw_config:
            config=json.loads(raw_config)
        else:
            config=[{"mode":"public","category":"work-tees"}]
            if (os.environ.get("PFG_LOGO_BASE64") or "").strip():
                config.append({"mode":"pfg","category":"work-tees"})
        with TemporaryDirectory() as tmp:
            for entry in config:
                mode,category=entry["mode"],entry["category"]
                if mode not in {"pfg","public","cargo"} or category not in GEAR:
                    raise ValueError("Unknown audience or category")
                args=["--submit","--mode",mode,"--category",category]
                for key in ("template","provider","blueprint","position"):
                    if key in entry:
                        args.extend(["--"+key,str(entry[key])])
                if entry.get("colors"):
                    args.extend(["--colors",*entry["colors"]])
                if mode=="pfg":
                    logo=Path(tmp)/"pfg_logo.png"
                    logo.write_bytes(base64.b64decode(os.environ["PFG_LOGO_BASE64"],validate=True))
                    args.extend(["--logo",str(logo)])
                try:
                    run("generate_merch.py",args)
                except subprocess.CalledProcessError as exc:
                    print(f"WARNING: Skipped {mode}/{category} due to generator error (exit {exc.returncode})", file=sys.stderr)
    run("sync_catalog.py",[])


if __name__=="__main__":
    main()
