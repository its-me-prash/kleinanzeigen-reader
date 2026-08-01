"""Offline unit tests for kl_reader.signals (no network)."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kl_reader import signals


class TestSignals(unittest.TestCase):

    def test_ad_id(self):
        self.assertEqual(signals.ad_id("/s-anzeige/vw-golf/3451042792-216-8032"), "3451042792")
        self.assertEqual(signals.ad_id("3451042792"), "3451042792")
        self.assertIsNone(signals.ad_id("no-id-here"))

    def test_detect_status(self):
        self.assertEqual(signals.detect_status('<div id="viewad-title">x</div>'), "active")
        self.assertEqual(signals.detect_status("Diese Anzeige ist reserviert"), "reserved")
        self.assertEqual(signals.detect_status('"status":"sold"'), "sold")

    def test_price_reduction(self):
        self.assertEqual(
            signals.price_reduction({"original_price": 6900, "price_exact": 5500})["drop_pct"], 20.3
        )
        # no reduction when current >= original
        self.assertIsNone(signals.price_reduction({"original_price": 100, "price_exact": 200}))
        self.assertIsNone(signals.price_reduction({"price_exact": 200}))

    def test_seller_other_ads(self):
        html = '<a href="/s-anzeige/vw-golf/3451042792">g</a> <a href="/s-anzeige/bmw/1234567890">b</a>'
        ads = signals.seller_other_ads(html)
        self.assertEqual({a["id"] for a in ads}, {"3451042792", "1234567890"})

    def test_price_tracker_roundtrip_and_dedup(self):
        tf = os.path.join(tempfile.mkdtemp(), "pt.json")
        pt = signals.PriceTracker(path=tf)
        pt.record("999", 6900, url="http://x")
        pt.record("999", 6900)          # duplicate consecutive -> ignored
        pt.record("999", 6500)
        prices = [p for _, p in pt.series("999")]
        self.assertEqual(prices, [6900.0, 6500.0])
        # persisted across instances
        self.assertEqual([p for _, p in signals.PriceTracker(path=tf).series("999")], [6900.0, 6500.0])


if __name__ == "__main__":
    unittest.main()
