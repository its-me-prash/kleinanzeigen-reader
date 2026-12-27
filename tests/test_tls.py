"""Outgoing HTTPS must verify certificates: a bearer token or cookie may travel with it."""

import os
import re
import ssl
import sys
import unittest
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kl_reader import scraper

UNSAFE = re.compile(r"CERT_NONE|check_hostname\s*=\s*False|verify\s*=\s*False"
                    r"|_create_unverified_context")


class TestTls(unittest.TestCase):

    def test_opener_verifies_certificates(self):
        handler = next(h for h in scraper._make_opener().handlers
                       if isinstance(h, urllib.request.HTTPSHandler))
        self.assertEqual(handler._context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(handler._context.check_hostname)

    def test_no_disabled_verification_in_either_copy(self):
        hits = []
        for pkg in ("kl_reader", os.path.join("claude-skill", "kl_reader")):
            folder = os.path.join(ROOT, pkg)
            for name in sorted(os.listdir(folder)):
                if name.endswith(".py"):
                    with open(os.path.join(folder, name), encoding="utf-8") as f:
                        if UNSAFE.search(f.read()):
                            hits.append(os.path.join(pkg, name))
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
