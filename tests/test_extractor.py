"""
tests/test_extractor.py — unit tests for kl_reader.extractor
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kl_reader.extractor import extract, _detect_category
from kl_reader.analyzer  import get_flags, get_rating, identify_bmw_motor
from kl_reader.comparator import is_duplicate


# ── Minimal HTML fixtures ─────────────────────────────────────────────────────

def _make_html(ad_attrs: str, li: str = "0", price: str = "1400",
               title: str = "BMW E87 120d", desc: str = "Test listing",
               ld_type: str = "Product") -> str:
    return f"""
<html>
<head>
<script type="application/ld+json">
{{"@context":"https://schema.org","@type":"{ld_type}","name":"{title}",
"description":"{desc}","image":"https://img.kleinanzeigen.de/test.jpg",
"offers":{{"@type":"OFFER","price":"{price}","priceCurrency":"EUR"}}}}
</script>
</head>
<body>
<script>
var data = {{"ad_attributes": "{ad_attrs}", "li": "{li}",
"lsc": ["0"], "l2_location_name": "Neuenburg am Rhein", "plz": "79395",
"ExactPreis": "{price}", "Kilometerstand": "380001"}};
</script>
<span class="badgepill">Privater Nutzer</span>
<script type="application/ld+json">
{{"@context":"https://schema.org","@type":"ImageObject",
"contentUrl":"https://img.kleinanzeigen.de/api/v1/prod-ads/images/95/abc123?rule=$_59.AUTO"}}
</script>
</body>
</html>"""


_CAR_ATTRS = "km:380001|aussenfarbe:blau|schaden:t|power:163|fuel:diesel|shift:manuell|tuevdate:2026-04|ezdate:2026-04|marke:bmw|model:1er|schadstoffklasse:euro4|material_innenausstattung:volleder|typ:andere"
_IMMO_ATTRS = "zimmer:3|wohnflaeche:75|kaltmiete:900"
_ELEC_ATTRS = "zustand:gut"


class TestExtractor(unittest.TestCase):

    def test_vehicle_basic(self):
        html = _make_html(_CAR_ATTRS)
        d = extract(html)
        self.assertEqual(d["category"], "fahrzeuge")
        self.assertEqual(d["km"], "380001")
        self.assertTrue(d["damage"])
        self.assertEqual(d["power_ps"], "163")
        self.assertEqual(d["gearbox"], "manuell")
        self.assertEqual(d["brand"], "bmw")
        self.assertEqual(d["emission"], "euro4")

    def test_damage_flag_false(self):
        attrs = _CAR_ATTRS.replace("schaden:t", "schaden:f")
        html = _make_html(attrs)
        d = extract(html)
        self.assertFalse(d["damage"])

    def test_price_extraction(self):
        html = _make_html(_CAR_ATTRS, price="2500")
        d = extract(html)
        self.assertEqual(d["price_raw"], "2500")

    def test_immobilien_category(self):
        html = _make_html(_IMMO_ATTRS, title="3-Zimmer Wohnung")
        d = extract(html)
        self.assertEqual(d["category"], "immobilien")
        self.assertEqual(d["rooms"], "3")

    def test_elektronik_category(self):
        html = _make_html(_ELEC_ATTRS, title="iPhone 14 Pro wie neu")
        d = extract(html)
        self.assertEqual(d["category"], "elektronik")

    def test_private_seller(self):
        html = _make_html(_CAR_ATTRS, li="0")
        d = extract(html)
        self.assertEqual(d["seller_type"], "private")

    def test_commercial_seller_li1(self):
        html = _make_html(_CAR_ATTRS, li="1")
        d = extract(html)
        self.assertEqual(d["seller_type"], "commercial")

    def test_image_extraction(self):
        html = _make_html(_CAR_ATTRS)
        d = extract(html)
        self.assertGreater(len(d["images"]), 0)
        self.assertIn("$_57.JPG", d["images"][0])  # 1600x1096 — max rule (v1.1)

    def test_city_plz(self):
        html = _make_html(_CAR_ATTRS)
        d = extract(html)
        self.assertEqual(d["city"], "Neuenburg am Rhein")
        self.assertEqual(d["plz"], "79395")


class TestAnalyzer(unittest.TestCase):

    def _data(self, attrs=_CAR_ATTRS, li="0"):
        return extract(_make_html(attrs, li=li))

    def test_damage_flag(self):
        d = self._data()
        flags = get_flags(d)
        levels = [f[0] for f in flags]
        self.assertIn("crit", levels)

    def test_no_damage_no_crit(self):
        attrs = _CAR_ATTRS.replace("schaden:t", "schaden:f")
        d = self._data(attrs=attrs)
        flags = get_flags(d)
        crits = [f for f in flags if f[0] == "crit"]
        self.assertEqual(len(crits), 0)

    def test_rating_damaged_car(self):
        d = self._data()
        flags = get_flags(d)
        r = get_rating(d, flags)
        self.assertLessEqual(r, 2)

    def test_bmw_motor_n47(self):
        m = identify_bmw_motor("163", "2008-03")
        self.assertIsNotNone(m)
        self.assertEqual(m["risk"], "high")

    def test_bmw_motor_m47(self):
        m = identify_bmw_motor("163", "2006-05")
        self.assertIsNotNone(m)
        self.assertEqual(m["risk"], "low")


class TestComparator(unittest.TestCase):

    def _car(self, km, price, damage=True):
        attrs = f"km:{km}|aussenfarbe:blau|schaden:{'t' if damage else 'f'}|power:163|fuel:diesel|shift:manuell|tuevdate:2026-04|ezdate:2026-04|marke:bmw|schadstoffklasse:euro4|material_innenausstattung:volleder"
        return extract(_make_html(attrs, price=str(price)))

    def test_duplicate_detected(self):
        a = self._car(380001, 1400)
        b = self._car(380193, 1300)
        result = is_duplicate(a, b)
        self.assertTrue(result["is_duplicate"])

    def test_different_cars_not_duplicate(self):
        a = self._car(50000, 8000, damage=False)
        b = self._car(380000, 1000, damage=True)
        result = is_duplicate(a, b)
        self.assertFalse(result["is_duplicate"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
