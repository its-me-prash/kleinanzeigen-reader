"""Offline unit tests for kl_reader.auth (no network — construction + headers only)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kl_reader import auth


class TestAuth(unittest.TestCase):

    def test_unauthenticated_by_default(self):
        s = auth.Session(bearer="", cookie="")
        self.assertFalse(s.authenticated)

    def test_bearer_normalisation_and_headers(self):
        s = auth.Session(bearer="Bearer abc.def")   # leading "Bearer " stripped
        self.assertEqual(s.bearer, "abc.def")
        h = s._headers()
        self.assertEqual(h["Authorization"], "Bearer abc.def")
        self.assertEqual(h["X-ECG-Authorization-User"], "Bearer abc.def")
        self.assertIn("X-ECG-USER-VERSION", h)

    def test_cookie_header(self):
        s = auth.Session(cookie="a=1; b=2")
        self.assertTrue(s.authenticated)
        self.assertEqual(s._headers()["Cookie"], "a=1; b=2")

    def test_env_fallback(self):
        os.environ["KA_BEARER"] = "tok123"
        os.environ["KA_USER_ID"] = "42"
        try:
            s = auth.Session()
            self.assertEqual(s.bearer, "tok123")
            self.assertEqual(s.user_id, "42")
        finally:
            del os.environ["KA_BEARER"]
            del os.environ["KA_USER_ID"]

    def test_account_calls_require_user_id(self):
        s = auth.Session(bearer="x")  # no user_id
        with self.assertRaises(auth.AuthError):
            s.my_ads()

    def test_num_parser(self):
        self.assertEqual(auth._num({"value": 12}), 12)
        self.assertEqual(auth._num({"numVisits": 7}), 7)
        self.assertEqual(auth._num(5), 5)
        self.assertIsNone(auth._num({"nope": 1}))
        self.assertIsNone(auth._num(None))


if __name__ == "__main__":
    unittest.main()
