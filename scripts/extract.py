#!/usr/bin/env python3
"""
kleinanzeigen-reader v2 — extract.py
Universal extractor for any kleinanzeigen.de listing.
Includes dealer detection, category auto-detection, and red flag analysis.

No external dependencies — Python stdlib only.

Usage:
    python3 extract.py <html_file>
    python3 extract.py <html_file> --json
    python3 extract.py <html_file> --images
"""

import re
import json
import sys
import argparse
from typing import Optional


# ── Helpers ───────────────────────────────────────────────────────────────────

def _first(matches: list, default="") -> str:
    return matches[0] if matches else default

def _fmt_km(km_str: str) -> str:
    try:
        return f"{int(km_str):,}".replace(",", ".") + " km"
    except (ValueError, TypeError):
        return km_str or "?"

def _fmt_price(value: str, currency: str = "EUR") -> str:
    try:
        return f"{int(float(value)):,}".replace(",", ".") + f" {currency}"
    except (ValueError, TypeError):
        return f"{value} {currency}" if value else "?"


# ── Core Extractor ─────────────────────────────────────────────────────────────

def extract_listing(html: str) -> dict:
    """
    Extract all available structured data from a Kleinanzeigen listing HTML page.
    Returns a flat dict with all fields (missing fields = empty string).
    """
    result: dict = {}

    # ── Source A: Schema.org JSON-LD ──────────────────────────────────────────
    ld_blocks = re.findall(
        r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
        html, re.DOTALL
    )
    for block in ld_blocks:
        try:
            data = json.loads(block)
            if data.get("@type") == "Product":
                result["title"]         = data.get("name", "")
                result["description"]   = data.get("description", "")
                result["price_raw"]     = data.get("offers", {}).get("price", "")
                result["currency"]      = data.get("offers", {}).get("priceCurrency", "EUR")
                result["image_main"]    = data.get("image", "")
        except (json.JSONDecodeError, AttributeError):
            continue

    # ── Source B: ad_attributes GTM string ───────────────────────────────────
    attr_matches = re.findall(r'"ad_attributes"\s*:\s*"([^"]+)"', html)
    raw_attrs: dict = {}
    if attr_matches:
        for part in attr_matches[0].split("|"):
            if ":" in part:
                k, _, v = part.partition(":")
                raw_attrs[k.strip()] = v.strip()
    result["_raw_attrs"] = raw_attrs

    # Automotive fields
    result["km"]            = raw_attrs.get("km", "")
    result["ez_date"]       = raw_attrs.get("ezdate", "")
    result["tuev_date"]     = raw_attrs.get("tuevdate", "")
    result["power_ps"]      = raw_attrs.get("power", "")
    result["fuel"]          = raw_attrs.get("fuel", "")
    result["gearbox"]       = raw_attrs.get("shift", "")
    result["color_ext"]     = raw_attrs.get("aussenfarbe", "")
    result["interior"]      = raw_attrs.get("material_innenausstattung", "")
    result["body_type"]     = raw_attrs.get("typ", "")
    result["brand"]         = raw_attrs.get("marke", "")
    result["model"]         = raw_attrs.get("model", "")
    result["emission"]      = raw_attrs.get("schadstoffklasse", "")
    result["doors"]         = raw_attrs.get("anzahl_tueren", "")
    result["damage"]        = raw_attrs.get("schaden", "") == "t"
    result["equipment"]     = raw_attrs.get("ausstattung", "").replace("|", ", ")

    # Real estate fields
    result["rooms"]         = raw_attrs.get("zimmer", "")
    result["floor_space"]   = raw_attrs.get("wohnflaeche", "")
    result["rent_cold"]     = raw_attrs.get("kaltmiete", "")
    result["property_type"] = raw_attrs.get("immobilientyp", "")

    # Condition (electronics, general)
    result["condition"]     = raw_attrs.get("zustand", "")
    result["defect"]        = raw_attrs.get("defekt", "") == "t"

    # ── Source C: DFP Bidder Block (more reliable for key fields) ────────────
    def _dfp(field: str) -> str:
        matches = re.findall(rf'"{field}"\s*:\s*"([^"]*)"', html)
        return _first([m for m in matches if m], "")

    price_exact = _dfp("ExactPreis")
    if price_exact:
        result["price_exact"] = price_exact
    km_dfp = _dfp("Kilometerstand")
    if km_dfp:
        result["km"] = km_dfp
    ez_dfp = _dfp("Erstzulassung")
    if ez_dfp:
        result["ez_date"] = ez_dfp

    # ── Source D: Seller / Dealer Detection ──────────────────────────────────
    # Signal 1: li field (0=private, 1=commercial)
    li_vals = re.findall(r'"li"\s*:\s*"(\d)"', html)
    li_val = _first(li_vals, "")

    # Signal 2: lsc field
    lsc_vals = re.findall(r'"lsc"\s*:\s*\["(\d)"', html)
    lsc_val = _first(lsc_vals, "")

    # Signal 3: Badge text in HTML
    is_pro_badge = bool(re.search(
        r'(Gewerblich(?:er)?\s*(?:Anbieter|Händler|Verkäufer)|PRO\s*Anbieter)',
        html, re.IGNORECASE
    ))
    is_private_badge = bool(re.search(
        r'Privater?\s*(?:Nutzer|Anbieter|Verkäufer)',
        html, re.IGNORECASE
    ))

    # Combine signals
    if li_val == "1" or lsc_val not in ("", "0") or is_pro_badge:
        result["seller_type"] = "commercial"
        result["seller_label"] = "⚠️ Gewerblich (Händler)"
    elif li_val == "0" or is_private_badge:
        result["seller_type"] = "private"
        result["seller_label"] = "✅ Privat"
    else:
        result["seller_type"] = "unknown"
        result["seller_label"] = "❓ Unbekannt"

    # Undeclared dealer heuristics
    undeclared_signals = 0
    desc_lower = result.get("description", "").lower()
    title_lower = result.get("title", "").lower()
    commercial_keywords = [
        "händler", "autohaus", "sofort verfügbar", "ankauf", "bestand",
        "gewährleistung", "garantie", "finanzierung", "inzahlungnahme",
        "festpreis", "mehrere verfügbar", "export"
    ]
    for kw in commercial_keywords:
        if kw in desc_lower or kw in title_lower:
            undeclared_signals += 1

    if result["seller_type"] == "private" and undeclared_signals >= 2:
        result["seller_label"] += " ⚠️ (mögl. Händler — kommerzielle Sprache erkannt)"
        result["undeclared_dealer_hint"] = True
    else:
        result["undeclared_dealer_hint"] = False

    # ── Source E: Location ────────────────────────────────────────────────────
    result["city"] = _first(re.findall(r'"l2_location_name"\s*:\s*"([^"]+)"', html))
    result["plz"]  = _first(re.findall(r'"plz"\s*:\s*"(\d{5})"', html))

    # ── Source F: Images ──────────────────────────────────────────────────────
    img_urls = re.findall(
        r'"contentUrl"\s*:\s*"(https://img\.kleinanzeigen\.de/api/v1/prod-ads/images/[^"]+)"',
        html
    )
    img_urls = [u.replace("&#61;", "=").replace("&#x3D;", "=") for u in img_urls]
    seen, images = set(), []
    for url in img_urls:
        base = url.split("?")[0]
        if base not in seen:
            seen.add(base)
            images.append(base + "?rule=$_59.AUTO")
    result["images"] = images

    # ── Category Detection ────────────────────────────────────────────────────
    result["category"] = _detect_category(result)

    # ── Red Flags ─────────────────────────────────────────────────────────────
    result["flags"] = _detect_flags(result)

    # ── Star Rating ───────────────────────────────────────────────────────────
    result["rating"] = _star_rating(result)

    return result


# ── Category Detection ─────────────────────────────────────────────────────────

def _detect_category(data: dict) -> str:
    attrs = data.get("_raw_attrs", {})
    title = data.get("title", "").lower()
    desc  = data.get("description", "").lower()

    # Vehicle
    if any(attrs.get(f) for f in ["km", "fuel", "power", "marke", "ezdate"]):
        return "fahrzeuge"

    # Real estate
    if any(attrs.get(f) for f in ["zimmer", "wohnflaeche", "kaltmiete", "immobilientyp"]):
        return "immobilien"
    if any(kw in title for kw in ["wohnung", "haus", "miete", "zimmer zu vermieten", "wg"]):
        return "immobilien"

    # Electronics
    electronics_keywords = [
        "iphone", "samsung", "laptop", "macbook", "ipad", "playstation",
        "xbox", "monitor", "drucker", "kamera", "tv", "fernseher", "handy",
        "smartphone", "tablet", "nintendo", "airpods", "kopfhörer"
    ]
    if any(kw in title or kw in desc for kw in electronics_keywords):
        return "elektronik"

    # Furniture / household
    furniture_keywords = [
        "sofa", "couch", "tisch", "stuhl", "regal", "schrank", "bett",
        "küche", "waschmaschine", "trockner", "kühlschrank", "spülmaschine",
        "lampe", "teppich", "spiegel"
    ]
    if any(kw in title or kw in desc for kw in furniture_keywords):
        return "moebelhaushalt"

    return "allgemein"


# ── Flag Detection ─────────────────────────────────────────────────────────────

def _detect_flags(data: dict) -> list:
    flags = []
    cat = data.get("category", "allgemein")

    # Universal flags
    if data.get("seller_type") == "commercial":
        flags.append("Gewerblicher Verkäufer — gesetzliche Gewährleistung gilt (§ 475 BGB)")
    if data.get("undeclared_dealer_hint"):
        flags.append("Möglicherweise undeklarierten Händler — kommerzielle Sprache im Text")

    # Vehicle flags
    if cat == "fahrzeuge":
        if data.get("damage"):
            flags.append("⚠️ SCHADEN deklariert (schaden:t)")
        try:
            km = int(data.get("km", 0))
            if km > 300000:
                flags.append(f"Hoher Kilometerstand: {km:,} km".replace(",", "."))
            elif km > 200000:
                flags.append(f"Erhöhter Kilometerstand: {km:,} km".replace(",", "."))
        except (ValueError, TypeError):
            pass
        tuev = data.get("tuev_date", "")
        ez   = data.get("ez_date", "")
        if tuev == ez and tuev:
            flags.append("TÜV-Datum = EZ-Datum — wahrscheinlich nicht ausgefüllt (abgelaufen?)")
        if not tuev:
            flags.append("Kein TÜV-Datum angegeben")

    # Electronics flags
    if cat == "elektronik":
        if data.get("defect"):
            flags.append("Als defekt/Bastlerware inseriert")
        cond = data.get("condition", "")
        if cond in ("akzeptabel", "defekt"):
            flags.append(f"Zustand: {cond}")

    return flags


# ── Star Rating ────────────────────────────────────────────────────────────────

def _star_rating(data: dict) -> str:
    score = 3
    cat = data.get("category", "allgemein")

    if cat == "fahrzeuge":
        try:
            km = int(data.get("km", 0))
            if km < 100000:   score += 1
            elif km > 250000: score -= 1
        except (ValueError, TypeError):
            pass
        if data.get("damage"): score -= 2
        tuev = data.get("tuev_date", "")
        ez   = data.get("ez_date", "")
        if tuev == ez and tuev: score -= 1

    if data.get("seller_type") == "commercial": score -= 0  # neutral — different context
    if data.get("undeclared_dealer_hint"):       score -= 1

    score = max(1, min(5, score))
    return "★" * score + "☆" * (5 - score)


# ── Human-Readable Output ──────────────────────────────────────────────────────

def format_human(data: dict) -> str:
    cat   = data.get("category", "allgemein")
    price = data.get("price_exact") or data.get("price_raw", "?")
    currency = data.get("currency", "EUR")

    rows = [
        ("Preis",         f"{_fmt_price(price, currency)}" if price != "?" else "?"),
        ("Verkäufertyp",  data.get("seller_label", "?")),
        ("Kategorie",     cat),
        ("Standort",      f"{data.get('plz','')} {data.get('city','?')}".strip()),
    ]

    if cat == "fahrzeuge":
        rows += [
            ("Kilometerstand", _fmt_km(data.get("km", "?"))),
            ("Erstzulassung",  data.get("ez_date", "?")),
            ("TÜV/HU bis",     data.get("tuev_date", "?") or "⚠️ nicht angegeben"),
            ("Leistung",       f"{data.get('power_ps', '?')} PS"),
            ("Kraftstoff",     data.get("fuel", "?")),
            ("Getriebe",       data.get("gearbox", "?")),
            ("Aussenfarbe",    data.get("color_ext", "?")),
            ("Innenraum",      data.get("interior", "?")),
            ("Karosserie",     data.get("body_type", "?")),
            ("Emissionsklasse",data.get("emission", "?")),
            ("Schaden",        "⚠️ JA" if data.get("damage") else "✅ Nein"),
        ]
        if data.get("equipment"):
            rows.append(("Ausstattung", data.get("equipment", "")))

    elif cat == "immobilien":
        rows += [
            ("Zimmer",        data.get("rooms", "?")),
            ("Wohnfläche",    f"{data.get('floor_space', '?')} m²"),
            ("Kaltmiete",     _fmt_price(data.get("rent_cold", "?"), "EUR") + "/Monat"),
            ("Typ",           data.get("property_type", "?")),
        ]

    elif cat == "elektronik":
        rows += [
            ("Zustand",       data.get("condition", "?")),
            ("Defekt",        "⚠️ JA" if data.get("defect") else "✅ Nein"),
        ]

    # Build table
    lines = [
        f"## {data.get('title', 'Unbekannte Anzeige')}",
        "",
        f"{'Feld':<22}  {'Wert'}",
        f"{'─'*22}  {'─'*32}",
    ]
    for k, v in rows:
        if v and v != "?":
            lines.append(f"{k:<22}  {v}")

    # Flags
    flags = data.get("flags", [])
    if flags:
        lines.append("")
        lines.append("**⚠️ Flags:**")
        for f in flags:
            lines.append(f"  • {f}")

    # Description
    desc = data.get("description", "")
    if desc:
        lines.append("")
        lines.append(f"**Beschreibung:** {desc}")

    # Images
    imgs = data.get("images", [])
    lines.append("")
    lines.append(f"**Bilder ({len(imgs)}):**")
    for i, url in enumerate(imgs, 1):
        lines.append(f"  [{i}] {url}")

    # Rating
    lines.append("")
    lines.append(f"**Gesamtbewertung:** {data.get('rating', '?')}")

    return "\n".join(lines)


# ── CLI ────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Extract Kleinanzeigen listing data")
    parser.add_argument("html_file", help="Path to saved HTML file")
    parser.add_argument("--json",   action="store_true", help="Output raw JSON")
    parser.add_argument("--images", action="store_true", help="Print image URLs only")
    args = parser.parse_args()

    with open(args.html_file, encoding="utf-8", errors="replace") as f:
        html = f.read()

    data = extract_listing(html)
    # Remove internal raw attrs from JSON output to keep it clean
    output = {k: v for k, v in data.items() if k != "_raw_attrs"}

    if args.json:
        print(json.dumps(output, indent=2, ensure_ascii=False))
    elif args.images:
        for url in data.get("images", []):
            print(url)
    else:
        print(format_human(data))


if __name__ == "__main__":
    main()
