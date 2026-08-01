"""
kl_reader/auth.py — optional authenticated mode ("bring your own session").

You supply YOUR OWN kleinanzeigen.de session. Nothing is read from your browser on
disk — you pass it in explicitly (constructor arg or env var). Get it from your
logged-in browser: DevTools → Network → any request to `api.kleinanzeigen.de` →
copy the `Authorization: Bearer …` value (or copy the `Cookie` header).

With a session you can read what the platform serves to ANY logged-in user — this is
exactly what the official app and the Kleinanzeigen-Enhanced extension do:

  * full ad JSON            GET api/ads/{adId}.json
  * 👀 visitor counts       GET api/v2/counters/ads/vip/{adId}     (ANY ad, no starring)
  * ⭐ watch counts         GET api/v2/counters/ads/watchlist
  * your own ads / drafts   GET api/users/{userId}/ads.json  · ads/paused/{adId}.json …
  * search                  GET api/ads.json?...

It does NOT unlock *other users'* paused / deleted / draft ads: those endpoints are
owner-scoped and the server returns 403 to your token regardless of login
(see references/mobile-api.md §7). For those, Wayback/cache is the only route.

Env vars (all optional): KA_BEARER, KA_COOKIE, KA_USER_ID.
Credentials are never logged or persisted by this module.

NOTE: This is code-complete but not live-validated in this repo (the mobile API can
only be exercised with a real session). Treat 401/403 as "refresh your token".
"""

import os
import re
import ssl
import json
import gzip
import io
import urllib.request
import urllib.error
from typing import Optional, Iterable

API = "https://api.kleinanzeigen.de/api"
WEB = "https://www.kleinanzeigen.de"

try:  # optional Chrome-TLS transport (shared with scraper/signals)
    from curl_cffi import requests as _cf
    _HAS_CF = True
except Exception:  # noqa: BLE001
    _cf = None
    _HAS_CF = False

_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1"
)


class Session:
    """A read client that carries your own kleinanzeigen.de credentials."""

    def __init__(self, bearer: Optional[str] = None, cookie: Optional[str] = None,
                 user_id: Optional[str] = None):
        self.bearer = (bearer or os.environ.get("KA_BEARER") or "").strip()
        # accept a full "Bearer xxx" paste too
        self.bearer = re.sub(r"^Bearer\s+", "", self.bearer, flags=re.I)
        self.cookie = (cookie or os.environ.get("KA_COOKIE") or "").strip()
        self.user_id = (user_id or os.environ.get("KA_USER_ID") or "").strip() or None

    # ── plumbing ──────────────────────────────────────────────────────────────

    @property
    def authenticated(self) -> bool:
        return bool(self.bearer or self.cookie)

    def _headers(self, extra: Optional[dict] = None) -> dict:
        h = {
            "User-Agent": _UA,
            "Accept": "application/json",
            "Accept-Language": "de-DE,de;q=0.9",
            # ECG context headers used by the mobile API
            "X-ECG-USER-AGENT": "ebayk-android-app-2026.31.2",
            "X-ECG-USER-VERSION": "2026.31.2",
        }
        if self.bearer:
            h["Authorization"] = "Bearer " + self.bearer
            h["X-ECG-Authorization-User"] = "Bearer " + self.bearer
        if self.cookie:
            h["Cookie"] = self.cookie
        if extra:
            h.update(extra)
        return h

    def _get(self, url: str, extra_headers: Optional[dict] = None, timeout: int = 25):
        """GET → parsed JSON (dict/list) or None. Raises AuthError on 401/403."""
        headers = self._headers(extra_headers)
        if _HAS_CF:
            r = _cf.get(url, impersonate="chrome124", headers=headers, timeout=timeout)
            status, text = r.status_code, r.text
        else:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            try:
                req = urllib.request.Request(url, headers={**headers, "Accept-Encoding": "gzip"})
                with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
                    raw = resp.read()
                    if resp.headers.get("Content-Encoding") == "gzip":
                        raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
                    status, text = resp.status, raw.decode("utf-8", errors="replace")
            except urllib.error.HTTPError as e:
                status, text = e.code, ""
            except Exception as e:  # noqa: BLE001
                raise AuthError(f"request failed: {e}") from e
        if status in (401, 403):
            raise AuthError(f"HTTP {status} — token missing/expired or endpoint is "
                            f"owner-scoped (not yours). Refresh KA_BEARER from your browser.")
        if status != 200 or not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None

    # ── reads (any logged-in user) ────────────────────────────────────────────

    def ad(self, ad_id) -> Optional[dict]:
        """Full ad object (the clean JSON version of the VIP page)."""
        return self._get(f"{API}/ads/{ad_id}.json")

    def similar(self, ad_id) -> Optional[dict]:
        return self._get(f"{API}/ads/similar/{ad_id}.json")

    def seller_other_ads(self, ad_id) -> Optional[dict]:
        """Other *active* ads of the ad's seller (private sellers too)."""
        return self._get(f"{API}/ads/seller-other-ads/{ad_id}.json")

    def visitors(self, ad_id) -> Optional[int]:
        """👀 view count for ANY ad (no starring needed)."""
        data = self._get(f"{API}/v2/counters/ads/vip/{ad_id}")
        return _num(data)

    def visitors_many(self, ad_ids: Iterable) -> dict:
        """Map {adId: views} for a batch of ads (per-ad calls)."""
        out = {}
        for a in ad_ids:
            try:
                out[str(a)] = self.visitors(a)
            except AuthError:
                raise
            except Exception:  # noqa: BLE001
                out[str(a)] = None
        return out

    def watchers(self, ad_id) -> Optional[int]:
        """⭐ watchlist/favourite count for an ad."""
        data = self._get(f"{API}/v2/counters/ads/watchlist?adId={ad_id}")
        return _num(data)

    def search(self, **params) -> Optional[dict]:
        """SRP search. Pass CAPI query params (q, categoryId, locationId, ...)."""
        qs = "&".join(f"{k}={urllib.request.quote(str(v))}" for k, v in params.items())
        return self._get(f"{API}/ads.json" + (f"?{qs}" if qs else ""))

    # ── your own account (requires user_id + your token) ──────────────────────

    def my_ads(self) -> Optional[dict]:
        self._require_user()
        return self._get(f"{API}/users/{self.user_id}/ads.json")

    def my_ad(self, ad_id, state: str = "active") -> Optional[dict]:
        """One of your own ads. state ∈ 'active' | 'paused' (deactivated)."""
        self._require_user()
        return self._get(f"{API}/users/{self.user_id}/ads/{state}/{ad_id}.json")

    def my_watchlist(self) -> Optional[dict]:
        self._require_user()
        return self._get(f"{API}/users/{self.user_id}/watchlist.json")

    def _require_user(self):
        if not self.user_id:
            raise AuthError("set user_id (or KA_USER_ID) for account-scoped calls.")


class AuthError(RuntimeError):
    pass


def _num(data):
    """Pull a numeric counter value out of the counter response shape."""
    if data is None:
        return None
    if isinstance(data, (int, float)):
        return int(data)
    if isinstance(data, dict):
        for k in ("value", "numVisits", "count", "total"):
            if isinstance(data.get(k), (int, float)):
                return int(data[k])
    return None
