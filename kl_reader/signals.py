"""
kleinanzeigen-reader — signals.py

Demand / seller / price signals that go beyond the static listing page:

  * view_counter()      — how many times an ad was viewed (VZTA signal)
  * seller_portfolio()  — a pro seller's other listings (/pro/<slug>)
  * seller_other_ads()  — any seller's other *active* ads, parsed from the page
  * detect_status()     — active / reserved / sold from page markers
  * price_reduction()   — native "was X, now Y" if the ad was discounted
  * PriceTracker        — local snapshot store → build a real price history yourself

Design: stdlib-first (zero dependencies). If `curl_cffi` is installed it is used
automatically for a Chrome-TLS fingerprint that sails past DataDome; otherwise a
plain urllib request with a mobile User-Agent is used.

Scope: everything here is read-only and either public or your-own-account. It does
NOT touch other users' private/deactivated ads or edit anyone's listings — see
references/mobile-api.md §7.
"""

import os
import re
import ssl
import json
import time
import gzip
import io
import urllib.request
import urllib.error
from typing import Optional

BASE = "https://www.kleinanzeigen.de"

_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1"
)

_AD_ID = re.compile(r"/(\d{10})(?:-\d+-\d+)?")

# Optional hardened transport (curl_cffi, Chrome TLS impersonation).
try:  # pragma: no cover - depends on optional dependency
    from curl_cffi import requests as _cf
    _HAS_CF = True
except Exception:  # noqa: BLE001
    _cf = None
    _HAS_CF = False


def ad_id(url_or_html: str) -> Optional[str]:
    """Pull the 10-digit ad id out of a URL, a page, or a bare id string."""
    if url_or_html and url_or_html.strip().isdigit() and len(url_or_html.strip()) == 10:
        return url_or_html.strip()
    m = _AD_ID.search(url_or_html) or re.search(r"adId\s*[:=]\s*'?(\d{10})", url_or_html)
    return m.group(1) if m else None


def _get(url: str, headers: Optional[dict] = None, timeout: int = 25):
    """GET returning (status_code, text). Uses curl_cffi if available, else urllib."""
    h = {"User-Agent": _UA, "Referer": BASE + "/", "Accept-Language": "de-DE,de;q=0.9"}
    if headers:
        h.update(headers)

    if _HAS_CF:
        r = _cf.get(url, impersonate="chrome124", headers=h, timeout=timeout)
        return r.status_code, r.text

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    try:
        req = urllib.request.Request(url, headers={**h, "Accept-Encoding": "gzip"})
        with urllib.request.urlopen(req, context=ctx, timeout=timeout) as resp:
            raw = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
            return resp.status, raw.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


# ── View counter ──────────────────────────────────────────────────────────────

def view_counter(ad_id_or_url: str, referer: Optional[str] = None) -> Optional[int]:
    """
    Number of times the ad was viewed (public web XHR endpoint).

    High views + old creationDate = stale/overpriced → negotiation leverage.
    Returns None if unavailable.
    """
    aid = ad_id(ad_id_or_url) or (ad_id_or_url if ad_id_or_url.isdigit() else None)
    if not aid:
        return None
    status, text = _get(
        f"{BASE}/s-vac-inc-get.json?adId={aid}",
        headers={"X-Requested-With": "XMLHttpRequest",
                 **({"Referer": referer} if referer else {})},
    )
    if status == 200 and text:
        try:
            return json.loads(text).get("numVisits")
        except (json.JSONDecodeError, AttributeError):
            return None
    return None


# ── Seller portfolios ─────────────────────────────────────────────────────────

def seller_portfolio(pro_slug: str, limit: int = 60) -> list:
    """All current ads of a pro seller (/pro/<slug>) — comparison objects / local price level."""
    status, text = _get(f"{BASE}/pro/{pro_slug}")
    if status != 200 or not text:
        return []
    return _ads_from_html(text, limit)


def seller_other_ads(html: str, limit: int = 60) -> list:
    """
    Other *active* ads of the same seller, parsed from a listing page.
    Works for private sellers too (mirrors CAPI `ads/seller-other-ads/{adId}`).
    """
    return _ads_from_html(html, limit)


def _ads_from_html(html: str, limit: int) -> list:
    ads, seen = [], set()
    for slug, aid in re.findall(r"/s-anzeige/([a-z0-9\-]+)/(\d{10})", html):
        if aid in seen:
            continue
        seen.add(aid)
        ads.append({"id": aid, "slug": slug, "url": f"{BASE}/s-anzeige/{slug}/{aid}"})
        if len(ads) >= limit:
            break
    return ads


# ── Status (reserved / sold / active) ─────────────────────────────────────────

def detect_status(source: str) -> str:
    """
    Best-effort ad status from page markers / an extracted status string.
    Returns one of: active | reserved | sold | deleted | unknown.
    """
    s = source.lower()
    if re.search(r'"status"\s*:\s*"reserved"|reserviert|reservation', s):
        return "reserved"
    if re.search(r'verkauft|"status"\s*:\s*"sold"', s):
        return "sold"
    if re.search(r'"status"\s*:\s*"(deleted|expired)"|anzeige (ist )?nicht mehr verf', s):
        return "deleted"
    if re.search(r'"status"\s*:\s*"active"|viewad-title', s):
        return "active"
    return "unknown"


# ── Native price reduction ("was X, now Y") ───────────────────────────────────

def price_reduction(html_or_data) -> Optional[dict]:
    """
    Extract the native pre-reduction price if the ad was discounted.
    Accepts raw HTML or an already-extracted dict.
    Returns {"original": float, "current": float, "drop_pct": float} or None.
    """
    original = current = None
    if isinstance(html_or_data, dict):
        original = html_or_data.get("original_price") or html_or_data.get("originalPrice")
        current = html_or_data.get("price_exact") or html_or_data.get("price_raw")
    else:
        h = html_or_data
        m = re.search(r'"originalPrice(?:InCents)?"\s*:\s*"?(\d+)', h)
        if m:
            val = int(m.group(1))
            original = val / 100 if "InCents" in m.group(0) else val
        c = re.search(r'"(?:priceAmount|price)"\s*:\s*"?(\d+(?:\.\d+)?)', h)
        if c:
            current = float(c.group(1))
    try:
        o, c = float(original), float(current)
    except (TypeError, ValueError):
        return None
    if o <= 0 or c <= 0 or o <= c:
        return None
    return {"original": o, "current": c, "drop_pct": round((o - c) / o * 100, 1)}


# ── Price tracker (build your own history) ────────────────────────────────────

class PriceTracker:
    """
    Local JSON snapshot store. Call record() on each visit (e.g. daily cron) to
    accumulate a real price history the platform does not expose.

        pt = PriceTracker()
        pt.record(ad_id, price, url=url)
        pt.series(ad_id)   # -> [(ts, price), ...]
    """

    def __init__(self, path: Optional[str] = None):
        self.path = path or os.path.join(
            os.path.expanduser("~"), ".kleinanzeigen-reader", "price_history.json"
        )
        self._data = self._load()

    def _load(self) -> dict:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            return {}

    def _save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self._data, f, ensure_ascii=False, indent=2)

    def record(self, ad_id_: str, price, url: Optional[str] = None, ts: Optional[int] = None):
        """Append a snapshot. De-duplicates consecutive identical prices."""
        try:
            price = float(price)
        except (TypeError, ValueError):
            return
        ts = ts if ts is not None else int(time.time())
        entry = self._data.setdefault(str(ad_id_), {"url": url, "snapshots": []})
        if url:
            entry["url"] = url
        snaps = entry["snapshots"]
        if snaps and snaps[-1]["price"] == price:
            return  # unchanged since last snapshot
        snaps.append({"ts": ts, "price": price})
        self._save()

    def series(self, ad_id_: str) -> list:
        return [(s["ts"], s["price"]) for s in self._data.get(str(ad_id_), {}).get("snapshots", [])]

    def history(self, ad_id_: str) -> dict:
        return self._data.get(str(ad_id_), {})
