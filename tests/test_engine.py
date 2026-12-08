from datetime import date
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"merch-engine"))
from generate_merch import art, surcharge
from printify import approved
from season import current


class EngineTests(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(current(date(2026,12,7))["slug"],"winter-run")
        self.assertEqual(current(date(2026,12,29))["slug"],"new-year")
        self.assertEqual(current(date(2026,9,19))["slug"],"driver-appreciation")
        self.assertIsNone(current(date(2026,2,4)))

    def test_export_alpha_is_binary(self):
        rendered = art("public",(830,830),"MILE AFTER / MILE","check",None)
        self.assertEqual(rendered.size,(830,830))
        self.assertEqual({index for index,n in enumerate(rendered.getchannel("A").histogram()) if n},{0,255})

    def test_surcharge(self):
        self.assertEqual(surcharge("Black / 2XL"),400)
        self.assertEqual(surcharge("Black / 3XL"),400)
        self.assertEqual(surcharge("Black / 4XL"),400)
        self.assertEqual(surcharge("Black / XL"),0)

    def test_product_approval(self):
        p={"id":"a","tags":["pfg"],"visible":True,"external":{"id":"linehaul:a"}}
        self.assertTrue(approved(p))
        self.assertFalse(approved({**p,"visible":False}))
        self.assertFalse(approved({**p,"tags":["pfg","public"]}))
        self.assertFalse(approved({**p,"external":None}))


if __name__ == "__main__":
    unittest.main()
