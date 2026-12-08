import os
from html import unescape
import re
import requests

APPROVAL_PREFIX = "linehaul:"
BASE = "https://api.printify.com/v1"


class Printify:
    def __init__(self):
        self.shop = os.environ["PRINTIFY_SHOP_ID"]
        if not self.shop.isdigit():
            raise ValueError("PRINTIFY_SHOP_ID must be numeric")
        self.session = requests.Session()
        self.session.headers.update(Authorization="Bearer " + os.environ["PRINTIFY_TOKEN"])

    def request(self, method, path, **kwargs):
        response = self.session.request(method, BASE + path, timeout=60, **kwargs)
        if not response.ok:
            raise RuntimeError(f"Printify {method} {path}: {response.status_code} {response.text[:550]}")
        return response.json() if response.content else None

    def shop_request(self, method, path, **kwargs):
        return self.request(method, f"/shops/{self.shop}/{path}", **kwargs)

    def verify_api_shop(self):
        shops = self.request("GET", "/shops.json")
        shop = next((shop for shop in shops if str(shop["id"]) == self.shop), None)
        allowed = {"custom_integration", "api", "disconnected"}
        if not shop or shop.get("sales_channel") not in allowed:
            channel = shop.get("sales_channel") if shop else "not_found"
            raise ValueError(f"PRINTIFY_SHOP_ID {self.shop} is not an API/custom store (sales_channel={channel!r}).")

    def products(self):
        page = 1
        while True:
            data = self.shop_request("GET", "products.json", params={"page": page, "limit": 50})
            yield from data["data"]
            if page >= data["last_page"]:
                return
            page += 1

    def upload(self, path):
        import base64
        return self.request("POST", "/uploads/images.json", json={
            "file_name": path.name, "contents": base64.b64encode(path.read_bytes()).decode()
        })["id"]


def audience(product):
    groups = {"public", "pfg"} & set(product.get("tags") or [])
    return next(iter(groups)) if len(groups) == 1 else None


def approved(product):
    return bool(product.get("visible") and not product.get("is_locked") and audience(product)
                and (product.get("external") or {}).get("id") == APPROVAL_PREFIX + product["id"])


def clean_description(value):
    return unescape(re.sub(r"<[^>]*>", " ", value)).strip()
