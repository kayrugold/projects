from copy import deepcopy
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from PIL import Image, ImageDraw, ImageOps
from requests import Timeout

from daily import PFG_CATEGORIES, pfg_plan, main as daily_main
from generate_merch import PFG_HOODIE_CANVAS, art as legacy_art
from linehaul_library import MANIFEST, load_library, read_manifest
from linehaul_plan import CAP_CONCEPTS, PROFILES, TARGETS, candidate_sets, counts_for, mode_targets, normalize, ranked, seasonal
from linehaul_print import FRONT_MARGIN, FRONT_TOP_INSET, position_rank, print_area
from linehaul_proof import garment_proof
from linehaul_render import garment_contrast, render, trimmed, validate_art
from linehaul_run import draft_batch, example_catalog, review_fingerprint, submit, work_history

DAY = date(2026, 12, 10)
NATIVE = {"mode": "native", "slogan": "COLD CHAIN / NIGHT SHIFT", "palette": "heritage",
          "font": "industrial", "layout": "industrial-stack"}
HYBRID = {**NATIVE, "mode": "hybrid", "layout": "hybrid-stack"}


def sample():
    image = Image.new("RGBA", (1100, 1000))
    ImageDraw.Draw(image).ellipse((50, 60, 1050, 950), fill="#f4cb88")
    return image


def entry(art_id=24):
    return {"id": art_id, "filename": f"{art_id:02d}_test.png", "theme": "Winter Trucking",
            "subject": "Semi truck in snow on a mountain", "asset_type": "Reusable Artwork-Only",
            "has_permanent_lettering": False, "lettering_text": None,
            "recommended_products": ["Heavyweight T-Shirts"], "suitable_garment_colors": ["Black"]}


def manifest(root, entries):
    path = root / MANIFEST
    path.write_text(json.dumps({"brand": "Linehaul Outfitters", "assets": entries, "total_assets": len(entries)}))
    return path


class ArtworkTests(unittest.TestCase):
    def test_validates_duplicates_paths_and_missing_artwork_24(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            manifest(root, [entry()])
            self.assertIn("Artwork 24: missing", load_library(root)[1][0])
            bad = {**entry(), "filename": "../24_test.png"}
            for values in ([entry(), entry()], [bad], [{**entry(), "lettering_text": "LINEHAUL"}]):
                with self.assertRaises(ValueError):
                    read_manifest(manifest(root, values))

    def test_rejects_rectangular_panels(self):
        artwork = Image.new("RGBA", (100, 100))
        ImageDraw.Draw(artwork).rectangle((8, 8, 95, 92), fill="black")
        with self.assertRaisesRegex(ValueError, "rectangular"):
            validate_art(artwork)

    def test_native_is_transparent_and_contrasts_against_dark_garment(self):
        ink, width = render(NATIVE, PROFILES["work-tees"])
        self.assertEqual(width, ink.width)
        self.assertGreater(garment_contrast(ink, "#131920"), 5)
        self.assertLess(garment_contrast(ink, "#faf5ed"), 2)
        self.assertEqual(ink.getpixel((0, 0))[3], 0)

    def test_long_chest_slogan_wraps_to_two_readable_lines(self):
        profile = {**PROFILES["work-tees"], "canvas": (800, 900)}
        design = {**NATIVE, "slogan": "KEEP THE EGGNOG COLD", "layout": "road-stripes"}
        ink, _ = render(design, profile)
        mask = Image.new("L", ink.size)
        mask.putdata([255 if pixel == (246, 228, 191, 255) else 0 for pixel in ink.getdata()])
        _, rows = mask.getprojection()
        self.assertEqual(sum(value and not previous for value, previous in zip(rows, [0, *rows])), 2)

    def test_small_placements_default_to_lettering_and_allow_embroidery_variants(self):
        for category, layout, color_count in (
            ("hats", "clean-lettering", 1),
            ("hats", "compact-emblem", 2),
            ("beanies", "compact-stripes", 2),
            ("pocket-tees", "compact-stripes", 1),
        ):
            with self.subTest(category=category, layout=layout):
                ink, _ = render({**NATIVE, "layout": layout}, PROFILES[category])
                full_colors = {pixel for pixel in ink.getdata() if pixel[-1] == 255}
                self.assertEqual(len(full_colors), color_count)

    def test_hat_emblems_are_distinct_two_color_compositions(self):
        artwork = []
        for layout, slogan, _ in CAP_CONCEPTS:
            ink, width = render({**NATIVE, "layout": layout, "slogan": slogan}, PROFILES["hats"])
            colors = {pixel for pixel in ink.getdata() if pixel[-1] == 255}
            self.assertEqual(len(colors), 2)
            self.assertGreater(width, 1050)
            artwork.append(ink.tobytes())
        self.assertEqual(len(set(artwork)), len(CAP_CONCEPTS))

    def test_batch_reserves_accents_for_a_minority_of_small_placements(self):
        candidates = candidate_sets(DAY, "test-assortment", [])
        for category, expected in (
            ("hats", ["cap-crest", "cap-lettering", None]),
            ("beanies", ["clean-lettering", None]),
            ("pocket-tees", ["clean-lettering", "clean-lettering"]),
        ):
            selected = []
            for layout in expected:
                result = ranked(candidates, category, {"native": 8}, seasonal(DAY), counts_for(selected), set())[0]
                if layout is None:
                    accents = {"cap-tractor", "cap-shop"} if category == "hats" else {"compact-emblem", "compact-stripes"}
                    self.assertIn(result["layout"], accents)
                else:
                    self.assertEqual(result["layout"], layout)
                selected.append({**result, "category": category})

    def test_premium_keeps_pixels_and_hybrid_places_text_outside_art(self):
        source = sample()
        art, available = render({**HYBRID, "mode": "premium"}, PROFILES["work-tees"], source)
        self.assertEqual(art.tobytes(), source.crop(source.getbbox()).tobytes())
        self.assertEqual(available, art.width)
        hybrid, available = render(HYBRID, PROFILES["work-tees"], source)
        self.assertGreater(hybrid.height, art.height)
        pixels = hybrid.getdata()
        art_color = art.getpixel((art.width//2, art.height//2))
        ends = [index//hybrid.width for index, pixel in enumerate(pixels) if pixel == art_color]
        lettering = [index//hybrid.width for index, pixel in enumerate(pixels) if pixel == (246, 228, 191, 255)]
        self.assertTrue(ends and lettering)
        self.assertLess(max(ends), min(lettering))
        self.assertLessEqual(available, hybrid.width)

    def test_manifest_lettering_always_excludes_hybrid(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "masters").mkdir()
            artwork = {**entry(1), "has_permanent_lettering": True, "lettering_text": "LINEHAUL"}
            manifest(root, [artwork])
            sample().save(root / "masters" / artwork["filename"])
            library, warnings = load_library(root)
            self.assertFalse(warnings)
            candidates = candidate_sets(DAY, "test", library)
            self.assertEqual([row["mode"] for row in candidates if "artwork" in row], ["premium"])


class BatchTests(unittest.TestCase):
    def test_pfg_hoodie_badge_fits_a_shallow_front_print_area(self):
        with TemporaryDirectory() as directory:
            logo = Path(directory) / "pfg.png"
            sample().save(logo)
            ink = trimmed(legacy_art(
                "pfg", PFG_HOODIE_CANVAS, "FIRST STOP / BEFORE DAWN",
                "2026-12-11-pfg-hoodies-first-stop-before-dawn-pfg-48800191937", logo,
            ))
        variant = {"id": 1, "price": 4499, "color": "black", "reference": None,
                   "placeholder": {"position": "front", "width": 4110, "height": 2740}}
        placement = print_area("hoodies", {}, ink, ink.width, (77, 29, [variant]),
                               {"black": garment_contrast(ink, "#15171a")})
        self.assertTrue(placement["variants"])

    def test_ordinary_daily_batch_includes_pfg_but_reviewed_batch_does_not(self):
        for reviewed in ("", f"{DAY}/reviewed/" + "a" * 64):
            with self.subTest(reviewed=bool(reviewed)), patch.dict("os.environ", {
                "OPERATION": "drafts-and-sync", "LINEHAUL_ARTWORK_DIR": "/synthetic",
                "LINEHAUL_REVIEWED_BATCH": reviewed, "MERCH_GEAR_CONFIG": "[]",
                "LINEHAUL_MODE_WEIGHTS": "", "GITHUB_RUN_ID": "1234"
            }, clear=True), patch("daily.Printify"), patch("daily.draft_batch", return_value=({"failures": []}, [])) as public_batch, patch("daily.pfg_batch") as crew_batch, patch("daily.run") as run:
                daily_main()
                public_batch.assert_called_once()
                self.assertEqual(crew_batch.call_count, 0 if reviewed else 1)
                run.assert_called_once_with("sync_catalog.py", [])

    def test_exhausted_pfg_slogans_skip_without_failing_public_batch(self):
        with patch("daily.PFG_EVERYDAY", []), patch("daily.custom_phrases", return_value={}):
            self.assertEqual(list(pfg_plan([], DAY, "pfg-1234")), [])

    def test_pfg_batch_uses_distinct_slogans_and_resumes_completed_slots(self):
        slot = "pfg-1234"
        first = list(pfg_plan([], DAY, slot))
        self.assertEqual(tuple(category for category, _ in first), PFG_CATEGORIES)
        self.assertEqual(len({normalize(slogan) for _, slogan in first}), len(PFG_CATEGORIES))
        self.assertTrue(all(len(line) <= 12 for line in dict(first)["hats"].split(" / ")))
        category, slogan = first[0]
        existing = {"title": f'{slogan.replace(" / ", " ")} | PFG work tee',
                    "tags": ["pfg", f"merch:{DAY}-pfg-{category}-draft-{slot}"]}
        self.assertEqual(list(pfg_plan([existing], DAY, slot)), first[1:])
        self.assertNotIn(normalize(slogan), {normalize(text) for _, text in pfg_plan([existing], DAY, "pfg-1235")})

    def test_review_fingerprint_depends_on_design_and_source(self):
        row = {**NATIVE, "category": "work-tees", "theme": "everyday", "artwork_id": "9",
               "title": "Test Tee", "tags": ["lh-master:original"], "art": "local.png"}
        identity = review_fingerprint([row])
        self.assertEqual(identity, review_fingerprint([{**row, "art": "runner.png"}]))
        self.assertNotEqual(identity, review_fingerprint([{**row, "slogan": "DIFFERENT"}]))
        self.assertNotEqual(identity, review_fingerprint([{**row, "tags": ["lh-master:other"]}]))

    def test_seasonal_window_and_custom_proportions(self):
        self.assertEqual(seasonal(DAY), {"everyday": 9, "winter": 8, "christmas": 8})
        self.assertIn("christmas", seasonal(date(2026, 11, 28)))
        self.assertNotIn("christmas", seasonal(date(2026, 12, 26)))
        self.assertEqual(sum(mode_targets({"native": 30, "hybrid": 50, "premium": 20}).values()), 25)

    def test_calendar_rotates_major_and_minor_themes_without_dropping_everyday(self):
        for day, expected in (
            (date(2027, 12, 22), {"everyday", "winter", "christmas", "new-year"}),
            (date(2027, 12, 29), {"everyday", "winter", "new-year"}),
            (date(2028, 2, 14), {"everyday", "winter", "valentines-day"}),
            (date(2028, 10, 31), {"everyday", "fall", "night-shift"}),
        ):
            with self.subTest(day=day):
                weights = seasonal(day)
                self.assertEqual(set(weights), expected)
                self.assertEqual(sum(weights.values()), 25)
                candidates = candidate_sets(day, "future-season", [])
                self.assertLessEqual(expected, {row["theme"] for row in candidates})

    def test_placement_resolution_pocket_and_embroidery(self):
        self.assertEqual(position_rank("pocket-tees", {"position": "front"}, None), 0)
        self.assertEqual(position_rank("pocket-tees", {"position": "back"}, None), 0)
        self.assertGreater(position_rank("pocket-tees", {"position": "pocket"}, None), 0)
        self.assertEqual(position_rank("work-tees", {"position": "neck"}, "neck"), 0)
        self.assertEqual(position_rank("hats", {"position": "front", "decoration_method": "dtf"}, None), 0)
        catalog = example_catalog("work-tees")
        ink, _ = render(NATIVE, PROFILES["work-tees"])
        with self.assertRaisesRegex(ValueError, "resolution"):
            print_area("work-tees", NATIVE, ink, 80, catalog, {"black": 3, "navy": 3, "charcoal": 3, "white": 3, "natural": 3})
        result = print_area("work-tees", NATIVE, ink, 1500, catalog,
                             {"black": 3, "navy": 1, "charcoal": 1, "white": 1, "natural": 1})
        layer = result["print_areas"][0]["placeholders"][0]["images"][0]
        self.assertGreaterEqual(layer["scale"], .58)
        self.assertLessEqual(layer["scale"] * 3600, 1500 * 300 / 200)
        self.assertEqual(len(result["variants"]), 1)

    def test_solid_panel_fails_on_apparel(self):
        ink = sample()
        with self.assertRaisesRegex(ValueError, "solid color panel"):
            print_area("work-tees", NATIVE, ink, ink.width, example_catalog("work-tees"), {})

    def test_full_front_scales_before_anchoring_visible_ink_near_top(self):
        for category, canvas, field, expected_constraint in (
            ("work-tees", (1600, 500), (4500, 5100), "width"),
            ("long-sleeves", (1600, 600), (3319, 3761), "width"),
            ("hoodies", (1600, 1420), (4110, 2740), "height"),
        ):
            with self.subTest(category=category):
                ink = Image.new("RGBA", canvas)
                ImageDraw.Draw(ink).ellipse((30, 24, ink.width - 31, ink.height - 31),
                                           outline="white", width=25)
                variant = {"id": 1, "price": 3000, "color": "black",
                           "placeholder": {"position": "front", "width": field[0], "height": field[1]},
                           "reference": {"x": .5, "y": .65, "scale": .60}}
                payload = print_area(category, NATIVE, ink, 3200, (1, 1, [variant]), {"black": 8})
                layer = payload["print_areas"][0]["placeholders"][0]["images"][0]
                height = layer["scale"] * field[0] / field[1] * ink.height / ink.width
                visible_top = layer["y"] - height / 2 + height * 24 / ink.height
                self.assertAlmostEqual(visible_top, FRONT_TOP_INSET)
                self.assertLessEqual(layer["y"] + height / 2, 1 - FRONT_MARGIN + .0001)
                if expected_constraint == "width":
                    self.assertAlmostEqual(layer["scale"], 1 - 2 * FRONT_MARGIN, places=3)
                else:
                    self.assertAlmostEqual(height, 1 - FRONT_TOP_INSET - FRONT_MARGIN, places=3)

    def test_configured_back_keeps_its_reference_anchor_and_scale(self):
        ink, width = render(NATIVE, PROFILES["work-tees"])
        reference = {"x": .5, "y": .6, "scale": .66}
        variant = {"id": 1, "price": 3000, "color": "black",
                   "placeholder": {"position": "back", "width": 3600, "height": 4500},
                   "reference": reference}
        payload = print_area("work-tees", NATIVE, ink, width, (1, 1, [variant]), {"black": 8})
        layer = payload["print_areas"][0]["placeholders"][0]["images"][0]
        self.assertEqual(layer, {**reference, "angle": 0})

    def test_sticker_art_and_lettering_share_one_cut_shape(self):
        illustration = Image.new("RGBA", (1300, 1050))
        draw = ImageDraw.Draw(illustration)
        draw.ellipse((15, 15, 455, 455), fill="#17252f")
        draw.ellipse((720, 540, 1260, 1035), fill="#61b7c6")
        for design, art in ((NATIVE, None), (HYBRID, illustration), ({**HYBRID, "mode": "premium"}, illustration)):
            with self.subTest(mode=design["mode"]):
                ink, width = render(design, PROFILES["stickers"], art)
                alpha = ink.getchannel("A")
                self.assertEqual(alpha.getextrema(), (0, 255))
                seed = next((i % ink.width, i // ink.width) for i, value in enumerate(alpha.tobytes()) if value == 255)
                ImageDraw.floodfill(alpha, seed, 128)
                self.assertEqual(alpha.getextrema(), (0, 128))
                placement = print_area("stickers", design, ink, width, example_catalog("stickers"), {})
                self.assertTrue(placement["variants"])

    def test_pocket_proof_places_ink_on_wearers_left_and_preserves_scale(self):
        ink = Image.new("RGBA", (100, 45), "#fff000")
        placeholder = {"position": "pocket", "width": 900, "height": 900}
        proof = garment_proof(ink, "pocket-tees", "black", placeholder, {"x": .5, "y": .5, "scale": .82},
                              (400, 300))
        points = [(i % 400, i // 400) for i, color in enumerate(proof.getdata()) if color == (255, 240, 0)]
        left = min(x for x, _ in points)
        right = max(x for x, _ in points)
        self.assertGreater(left, 200)
        self.assertAlmostEqual(right-left+1, 400 * .085 * .82, delta=1)

    def test_duplicate_history_and_timeout_reconcile(self):
        with TemporaryDirectory() as temp:
            ink = Path(temp) / "image.png"
            sample().save(ink)
            tags = ["public", "work-tees", "merch:lh2-slot", "lh-key:unique", "lh-pixels:print", "lh-slogan:phrase"]
            record = {"title": "Test", "description": "Workwear", "art": str(ink), "tags": tags,
                      "placement": {"print_areas": [{"placeholders": [{"images": [{}]}]}]}}
            existing = {"id": "product1", "tags": tags}
            api = Mock()
            api.upload.return_value = "image1"
            api.shop_request.side_effect = Timeout()
            api.products.return_value = [existing]
            self.assertEqual(submit(api, record, None), "product1")
            self.assertEqual(submit(api, record, existing), "product1")
            self.assertEqual(api.shop_request.call_count, 1)
            self.assertFalse(api.shop_request.call_args.kwargs["json"]["visible"])
            self.assertEqual(work_history([existing], "another")[1], {"unique", "print", "phrase"})

    def test_complete_dry_run_uses_all_three_modes_and_unique_art(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "masters").mkdir()
            entries = []
            for index in range(1, 22):
                theme = ("Everyday Trucking", "Winter Trucking", "Christmas Trucking")[(index-1)//7]
                artwork = {**entry(index), "theme": theme,
                           "subject": "Classic semi truck driving a highway with snow and a Christmas wreath",
                           "recommended_products": ["Heavyweight T-Shirts", "Long-Sleeve Tees", "Hoodies",
                                                    "Pocket-Print Tees", "Stickers"]}
                entries.append(artwork)
                size = (1800, 1660)
                alpha = Image.new("L", size)
                ImageDraw.Draw(alpha).ellipse((32+index, 50, 1770, 1585), fill=255)
                gradient = Image.linear_gradient("L").resize(size)
                image = ImageOps.colorize(gradient, (140, 125, 110), (250, 228, 180+index)).convert("RGBA")
                image.putalpha(alpha)
                image.save(root / "masters" / artwork["filename"])
            manifest(root, entries)
            report, results = draft_batch(DAY, "test", root / "run", root)
            self.assertEqual(report["rendered"], 25)
            self.assertEqual(report["actual"]["category"], TARGETS)
            self.assertEqual(set(report["actual"]["mode"]), {"native", "hybrid", "premium"})
            self.assertEqual(len({item["final_sha256"] for item in results}), 25)
            ids = [item["artwork_id"] for item in results if item["artwork_id"]]
            self.assertEqual(len(set(ids)), len(ids))
            self.assertTrue((root / "run" / "contact-sheet.jpg").is_file())


if __name__ == "__main__":
    unittest.main()
