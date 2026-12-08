"""Synchronize approved Printify products and optionally approve one reviewed draft."""
import argparse
import json

from printify import APPROVAL_PREFIX, Printify, approved, audience, clean_description
from season import ROOT, write_calendar

GEAR = json.loads((ROOT / "merch-engine/gear.json").read_text())


def serialize(product):
    return {"id": product["id"], "title": product["title"], "description": clean_description(product["description"]),
            "tags": product["tags"], "category": next((t for t in product["tags"] if t in GEAR),"work-tees"),
            "images": [{"src": im["src"], "variant_ids": im.get("variant_ids",[]), "default": im.get("is_default",False)}
                       for im in product.get("images",[]) if im.get("src","").startswith("https://")],
            "variants": [{k:v[k] for k in ("id","price","title","sku") if k in v}
                         for v in product["variants"] if v.get("is_enabled") and v.get("is_available") is True
                         and isinstance(v.get("price"),int) and v["price"] > 0]}


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(value,indent=2)+"\n")
    temp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--approve",metavar="PRODUCT_ID")
    actions.add_argument("--withdraw",metavar="PRODUCT_ID")
    parser.add_argument("--site",default="https://andysdevstudio.pages.dev")
    args=parser.parse_args()
    api=Printify()
    api.verify_api_shop()
    pid=args.approve or args.withdraw
    if pid:
        if not pid.isalnum():
            raise ValueError("Invalid Printify product ID")
        product=api.shop_request("GET",f"products/{pid}.json")
        group=audience(product)
        if not group or not any(t.startswith("merch:") for t in product["tags"]):
            raise ValueError("Select a generated product with one audience tag")
        if args.withdraw:
            tags=[t for t in (product.get("tags") or []) if t != "approved"]
            api.shop_request("PUT",f"products/{pid}.json",json={"visible":False,"tags":tags})
        else:
            if group == "pfg":
                handle = f"{args.site.rstrip('/')}/pfg/?item={pid}"
            elif group == "cargo":
                handle = f"{args.site.rstrip('/')}/#cargo-bay"
            else:
                handle = f"{args.site.rstrip('/')}/trucking-shirts/?item={pid}"
            tags = list(product.get("tags") or [])
            if "approved" not in tags:
                tags.append("approved")
            if (product.get("external") or {}).get("id") != APPROVAL_PREFIX+pid:
                try:
                    if not product.get("is_locked"):
                        api.shop_request("POST",f"products/{pid}/publish.json",
                                         json={key: True for key in ("title","description","images","variants","tags","keyFeatures","shipping_template")})
                    api.shop_request("POST",f"products/{pid}/publishing_succeeded.json",
                                     json={"external":{"id":APPROVAL_PREFIX+pid,"handle":handle}})
                except RuntimeError:
                    pass
            api.shop_request("PUT",f"products/{pid}.json",json={"visible":True,"tags":tags})
            if not approved(api.shop_request("GET",f"products/{pid}.json")):
                raise RuntimeError("Approval was not reflected by this Printify shop")
    groups={"public":[],"pfg":[],"cargo":[]}
    for product in api.products():
        if approved(product):
            item=serialize(product)
            if item["images"] and item["variants"]:
                groups[audience(product)].append(item)
    save(ROOT/"public/data/catalog.json",{"public":groups["public"],"cargo":groups["cargo"]})
    save(ROOT/"output/catalog.json",groups)
    write_calendar()
    print(f'Synced {len(groups["public"])} public, {len(groups["cargo"])} cargo, and {len(groups["pfg"])} crew products')


if __name__=="__main__":
    main()
