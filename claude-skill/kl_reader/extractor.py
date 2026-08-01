"""
kleinanzeigen-reader — extractor.py

Extracts structured data from Kleinanzeigen listing HTML using three sources:
  A) Schema.org JSON-LD
  B) ad_attributes GTM string
  C) DFP bidder block
  D) Seller type via li/lsc fields
  E) Image CDN URLs
"""

import re
import json
from typing import Optional


# ── Helpers ───────────────────────────────────────────────────────────────────

def _first(lst: list, default: str = "") -> str:
    return lst[0] if lst else default


def _dfp_field(html: str, field: str) -> str:
    """Extract a named field from the DFP/GTM bidder JS block."""
    matches = re.findall(rf'"{re.escape(field)}"\s*:\s*"([^"]*)"', html)
    return _first([m for m in matches if m])


# ── Main Extractor ────────────────────────────────────────────────────────────

def extract(html: str) -> dict:
    """
    Extract all available data from a Kleinanzeigen listing HTML page.

    Returns a flat dict. Missing fields are empty strings.
    """
    data: dict = {}

    # ── A: Schema.org JSON-LD ────────────────────────────────────────────────
    ld_blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html, re.DOTALL
    )
    for block in ld_blocks:
        try:
            d = json.loads(block)
            if d.get("@type") == "Product":
                data["title"]       = d.get("name", "")
                data["description"] = d.get("description", "")
                data["price_raw"]   = d.get("offers", {}).get("price", "")
                data["currency"]    = d.get("offers", {}).get("priceCurrency", "EUR")
                data["image_main"]  = d.get("image", "")
        except (json.JSONDecodeError, AttributeError):
            continue

    # ── B: ad_attributes pipe-string ────────────────────────────────────────
    attr_str = _first(re.findall(r'"ad_attributes"\s*:\s*"([^"]+)"', html))
    attrs: dict = {}
    if attr_str:
        for part in attr_str.split("|"):
            if ":" in part:
                k, _, v = part.partition(":")
                attrs[k.strip()] = v.strip()

    data["_attrs"] = attrs

    # Vehicle
    data["km"]       = attrs.get("km", "")
    data["ez_date"]  = attrs.get("ezdate", "")
    data["tuev"]     = attrs.get("tuevdate", "")
    data["power_ps"] = attrs.get("power", "")
    data["fuel"]     = attrs.get("fuel", "")
    data["gearbox"]  = attrs.get("shift", "")
    data["color"]    = attrs.get("aussenfarbe", "")
    data["interior"] = attrs.get("material_innenausstattung", "")
    data["body"]     = attrs.get("typ", "")
    data["brand"]    = attrs.get("marke", "")
    data["model"]    = attrs.get("model", "")
    data["emission"] = attrs.get("schadstoffklasse", "")
    data["doors"]    = attrs.get("anzahl_tueren", "")
    data["damage"]   = attrs.get("schaden", "") == "t"
    data["equipment"]= attrs.get("ausstattung", "").replace("|", ", ")

    # Real estate
    data["rooms"]      = attrs.get("zimmer", "")
    data["floor_m2"]   = attrs.get("wohnflaeche", "")
    data["cold_rent"]  = attrs.get("kaltmiete", "")
    data["prop_type"]  = attrs.get("immobilientyp", "")

    # Electronics / general condition
    data["condition"] = attrs.get("zustand", "")
    data["defect"]    = attrs.get("defekt", "") == "t"

    # ── C: DFP block — cleaner values for key numeric fields ────────────────
    price_exact = _dfp_field(html, "ExactPreis")
    if price_exact:
        data["price_exact"] = price_exact

    km_dfp = _dfp_field(html, "Kilometerstand")
    if km_dfp:
        data["km"] = km_dfp

    ez_dfp = _dfp_field(html, "Erstzulassung")
    if ez_dfp:
        data["ez_date"] = ez_dfp

    # ── D: Seller type ───────────────────────────────────────────────────────
    li_val  = _first(re.findall(r'"li"\s*:\s*"(\d)"', html))
    lsc_val = _first(re.findall(r'"lsc"\s*:\s*\["(\d)"', html))
    is_pro_badge     = bool(re.search(r'Gewerblich(?:er)?\s*(?:Anbieter|Händler)', html, re.I))
    is_private_badge = bool(re.search(r'Privater?\s*(?:Nutzer|Anbieter)', html, re.I))

    if li_val == "1" or (lsc_val not in ("", "0")) or is_pro_badge:
        data["seller_type"]  = "commercial"
        data["seller_label"] = "Gewerblich"
    elif li_val == "0" or is_private_badge:
        data["seller_type"]  = "private"
        data["seller_label"] = "Privat"
    else:
        data["seller_type"]  = "unknown"
        data["seller_label"] = "Unbekannt"

    # Undeclared dealer heuristic
    text = (data.get("title", "") + " " + data.get("description", "")).lower()
    commercial_kw = [
        "händler", "autohaus", "sofort verfügbar", "ankauf", "bestand",
        "gewährleistung", "finanzierung", "inzahlungnahme", "mehrere verfügbar",
    ]
    undeclared_hits = sum(1 for kw in commercial_kw if kw in text)
    data["undeclared_dealer"] = (data["seller_type"] == "private" and undeclared_hits >= 2)

    # ── E: Location ──────────────────────────────────────────────────────────
    data["city"] = _first(re.findall(r'"l2_location_name"\s*:\s*"([^"]+)"', html))
    data["plz"]  = _first(re.findall(r'"plz"\s*:\s*"(\d{5})"', html))

    # ── F: Images ────────────────────────────────────────────────────────────
    raw_urls = re.findall(
        r'"contentUrl"\s*:\s*"(https://img\.kleinanzeigen\.de/api/v1/prod-ads/images/[^"]+)"',
        html
    )
    raw_urls = [u.replace("&#61;", "=").replace("&#x3D;", "=") for u in raw_urls]
    seen, images = set(), []
    for u in raw_urls:
        base = u.split("?")[0]
        if base not in seen:
            seen.add(base)
            images.append(base + "?rule=$_57.JPG")  # 1600x1096, max resolution
    data["images"] = images

    # ── G: Hidden fields (present in the page JSON, not the rendered UI) ──────
    data.update(_hidden_fields(html))

    # ── H: Category auto-detection ───────────────────────────────────────────
    data["category"] = _detect_category(data)

    return data


def _hidden_fields(html: str) -> dict:
    """Fields the VIP page carries but does not render prominently."""
    out: dict = {}

    # Exact coordinates (UI only shows an approximate radius circle).
    lat = _first(re.findall(r'"latitude"\s*:\s*"?(-?\d{1,2}\.\d+)', html))
    lon = _first(re.findall(r'"longitude"\s*:\s*"?(-?\d{1,3}\.\d+)', html))
    if lat and lon:
        out["latitude"], out["longitude"] = lat, lon

    # Precise timestamps + seller tenure.
    for key, pat in (
        ("creation_date", r'"(?:creationDate|startDateTime|posterDate)"\s*:\s*"([^"]+)"'),
        ("user_since",    r'"(?:userSince|user-since|memberSince)"\s*:\s*"([^"]+)"'),
        ("poster_type",   r'"posterType"\s*:\s*"([^"]+)"'),
        ("price_type",    r'"priceType"\s*:\s*"([^"]+)"'),
        ("store_id",      r'"storeId"\s*:\s*"?(\d+)'),
    ):
        v = _first(re.findall(pat, html))
        if v:
            out[key] = v

    # Native price reduction (pre-discount price), if any.
    m = re.search(r'"originalPrice(InCents)?"\s*:\s*"?(\d+)', html)
    if m:
        val = int(m.group(2))
        out["original_price"] = val / 100 if m.group(1) else float(val)

    # Status marker (active / reserved / sold).
    low = html.lower()
    if re.search(r'reserviert|"status"\s*:\s*"reserved"', low):
        out["status"] = "reserved"
    elif re.search(r'"status"\s*:\s*"(sold|deleted|expired)"', low):
        out["status"] = re.search(r'"status"\s*:\s*"(sold|deleted|expired)"', low).group(1)
    else:
        out["status"] = "active"

    return out


def _detect_category(data: dict) -> str:
    attrs = data.get("_attrs", {})
    title = (data.get("title", "") + " " + data.get("description", "")).lower()

    if any(attrs.get(f) for f in ("km", "fuel", "power", "marke", "ezdate")):
        return "fahrzeuge"

    if any(attrs.get(f) for f in ("zimmer", "wohnflaeche", "kaltmiete")):
        return "immobilien"
    if any(kw in title for kw in ("wohnung", "miete", "zimmer zu", "wg-zimmer")):
        return "immobilien"

    electronics = ("iphone","samsung","laptop","macbook","ipad","playstation",
                   "xbox","monitor","handy","smartphone","tablet","nintendo",
                   "airpods","kopfhörer","kamera","tv","fernseher")
    if any(kw in title for kw in electronics):
        return "elektronik"

    furniture = ("sofa","couch","tisch","stuhl","regal","schrank","bett",
                 "küche","waschmaschine","kühlschrank","trockner","lampe")
    if any(kw in title for kw in furniture):
        return "moebelhaushalt"

    return "allgemein"
