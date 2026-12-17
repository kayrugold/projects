import json
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from PIL import Image
import simple_merch as m


class FakePrintify:
    def __init__(self):
        self.writes = []
        self.catalog_requests = []
        self.items = []

    def products(self):
        return iter(self.items)

    def request(self, method, path):
        self.catalog_requests.append(path)
        if path == "/catalog/blueprints.json":
            return [{"id": i+2000, "title": gear["query"]} for i, gear in enumerate(m.GEAR.values())]
        if path.endswith("/print_providers.json"):
            return [{"id": 1, "title": "Fake provider"}]
        if "/variants.json" in path:
            return {"variants": [
                {"id": 101, "options": {"color": "black", "size": "L"},
                 "placeholders": [{"position": "front", "width": 4500, "height": 5400}]},
                {"id": 102, "options": {"color": "black", "size": "L"},
                 "placeholders": [{"position": "wrap", "width": 2700, "height": 1100}]},
            ]}
        raise AssertionError(path)

    def upload(self, path):
        assert Path(path).exists()
        return "image-1"

    def shop_request(self, method, path, json=None):
        assert method == "POST"
        assert path == "products.json"
        assert json["visible"] is False
        self.writes.append(json)
        item = {"id": str(len(self.writes)), "tags": json["tags"]}
        self.items.append(item)
        return item


class TestSimpleMerch(unittest.TestCase):
    def test_fit_all_aspects(self):
        for size in [(4500,5400), (4000,3000), (1800,1200), (2700,1100), (900,900), (300,5000)]:
            for area in [(4500,5400),(900,900),(2700,1100),(1800,900)]:
                layer = m.fit(size, {"width":area[0],"height":area[1]})
                h = layer["scale"] * area[0] * size[1] / (area[1] * size[0])
                self.assertAlmostEqual(layer["y"] - h/2, .025)
                self.assertLessEqual(layer["y"] + h/2, .971)
                self.assertLessEqual(layer["scale"], .94)

    def test_transparent_trim_and_text(self):
        image = Image.new("RGBA",(100,100))
        image.paste((255,255,255,255),(20,10,80,60))
        self.assertEqual(m.trim(image).size,(60,50))
        self.assertEqual(m.phrase_image("NIGHT RUN / KEEP MOVING").mode,"RGBA")

    def test_manual_any_blueprint_including_mug(self):
        api = FakePrintify()
        with TemporaryDirectory() as d:
            manual = {"category":"mugs","blueprint":9876,"name":"Coffee Cup","phrase":"MY APPROVED PHRASE"}
            m.run_batch(api,"public",date(2026,12,17),"123",Path(d),[],[],manual=manual)
            self.assertEqual(len(api.writes),1)
            self.assertEqual(api.writes[0]["blueprint_id"],9876)
            self.assertIn("My Approved Phrase",api.writes[0]["title"])

    def test_any_clicked_blank_not_daily_restricted(self):
        api = FakePrintify()
        with TemporaryDirectory() as d, patch.object(m,"compose",return_value=Image.new("RGBA",(300,250),(255,255,255,255))):
            for i, category in enumerate(("tumblers", "beanies", "pocket-tees", "custom-blank")):
                manual = {"category":category,"blueprint":9900+i,"name":"Selected blank","phrase":"TEST DESIGN"}
                m.run_batch(api,"pfg",date(2026,12,17),str(i),Path(d),[],[],manual=manual)
                self.assertEqual(api.writes[-1]["blueprint_id"],9900+i)
                self.assertIn("pfg",api.writes[-1]["tags"])

    def test_25_each_brand_and_resume(self):
        api = FakePrintify()
        # Small synthetic art exercises the API, fitting and slot logic without large uploads.
        with TemporaryDirectory() as d, patch.object(m,"compose",return_value=Image.new("RGBA",(300,250),(255,255,255,255))):
            for audience in ("public","pfg"):
                result = m.run_batch(api,audience,date(2026,12,17),"123",Path(d)/audience,[],[])
                self.assertEqual(result["created"],25)
                self.assertEqual(Counter(p["tags"][1] for p in api.writes if audience in p["tags"]), {c:5 for c in m.DAILY_CATEGORIES})
                self.assertEqual(Counter(p["tags"][3] for p in api.writes if audience in p["tags"]), {"theme:"+t:n for t,n in m.THEME_COUNTS.items()})
                result = m.run_batch(api,audience,date(2026,12,17),"123",Path(d)/audience,[],[])
                self.assertEqual(result["existing"],25)
            self.assertEqual(len(api.writes),50)

    def test_device_inbox_and_theme_selection(self):
        import merch_inbox as i
        with TemporaryDirectory() as d:
            root = Path(d) / "device"; target = Path(d) / "cloud"
            i.init(root)
            folder = root / "pfg" / "casual"
            (folder / "phrases.txt").write_text("MY NEW PHRASE\n")
            Image.new("RGBA", (10,10), (1,2,3,255)).save(folder / "design.png")
            self.assertEqual(i.stage(root,target),2)
            (folder / "phrases.txt").write_text("MY SECOND PHRASE\n")
            i.stage(root,target)
            assets, phrases = i.read_inbox(target,"pfg",[])
            self.assertEqual(set(phrases["casual"]), {"MY NEW PHRASE","MY SECOND PHRASE"})
            self.assertEqual(len(assets["casual"]),1)
            self.assertEqual(i.read_inbox(target,"public",[])[1]["casual"],[])

    def test_read_only_preview(self):
        api = FakePrintify()
        with TemporaryDirectory() as d, patch.object(m,"compose",return_value=Image.new("RGBA",(300,250),(255,255,255,255))):
            result = m.run_batch(api,"public",date(2026,12,17),"123",Path(d),[],[],preview=True)
            self.assertEqual(result["previewed"],25)
            self.assertEqual(len(api.writes),0)

    def test_failed_batch_does_not_report_success(self):
        api = FakePrintify()
        with TemporaryDirectory() as d, patch.object(m,"compose",side_effect=ValueError("test failure")):
            with self.assertRaisesRegex(RuntimeError,"incomplete"):
                m.run_batch(api,"public",date(2026,12,17),"123",Path(d),[],[])
            report = json.loads((Path(d)/"report.json").read_text())
            self.assertEqual(len(report["failures"]),25)
            self.assertEqual(report["created"],0)
