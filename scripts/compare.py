#!/usr/bin/env python3
"""
kleinanzeigen-reader v2 — compare.py
Compare two or more listings side by side with dealer detection.

Usage:
    python3 compare.py listing1.html listing2.html [listing3.html ...]
    python3 compare.py listing1.html listing2.html --json
"""

import sys
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from extract import extract_listing, _fmt_km, _fmt_price


def check_duplicates(listings: list) -> dict:
    """Check if two listings are likely the same item."""
    if len(listings) < 2:
        return {"is_duplicate": False}

    a, b = listings[0], listings[1]
    cat = a.get("category", "allgemein")

    if cat == "fahrzeuge":
        check_fields = ["color_ext", "gearbox", "fuel", "power_ps", "emission", "interior", "brand"]
    elif cat == "immobilien":
        check_fields = ["rooms", "floor_space", "plz", "property_type"]
    elif cat == "elektronik":
        check_fields = ["brand", "model", "condition", "plz"]
    else:
        check_fields = ["city", "plz", "seller_type"]

    matches = sum(1 for f in check_fields if a.get(f) and a.get(f) == b.get(f))

    try:
        if cat == "fahrzeuge":
            km_diff = abs(int(a.get("km", 0)) - int(b.get("km", 0)))
        else:
            km_diff = 9999
    except (ValueError, TypeError):
        km_diff = 9999

    same_damage = a.get("damage") == b.get("damage")
    same_city   = a.get("city", "x") == b.get("city", "y")

    is_dup = (matches >= 4 and km_diff < 1000 and same_damage) or \
             (matches >= 5 and same_city)

    return {
        "is_duplicate": is_dup,
        "matching_fields": matches,
        "km_difference": km_diff if cat == "fahrzeuge" else None,
    }


def _row_value(data: dict, field: str) -> str:
    """Get display value for a comparison row field."""
    cat = data.get("category", "allgemein")

    if field == "preis":
        p = data.get("price_exact") or data.get("price_raw", "?")
        return _fmt_price(p, data.get("currency", "EUR"))
    if field == "verkaeufer":
        return data.get("seller_label", "?")
    if field == "km":
        return _fmt_km(data.get("km", "?"))
    if field == "ez":
        return data.get("ez_date", "?")
    if field == "tuev":
        return data.get("tuev_date", "?") or "❌ fehlt"
    if field == "schaden":
        return "⚠️  JA" if data.get("damage") else "✅ Nein"
    if field == "emission":
        return data.get("emission", "?")
    if field == "getriebe":
        return data.get("gearbox", "?")
    if field == "standort":
        return f"{data.get('plz','')} {data.get('city','?')}".strip()
    if field == "kategorie":
        return data.get("category", "?")
    if field == "zustand":
        return data.get("condition", "?")
    if field == "zimmer":
        return data.get("rooms", "?")
    if field == "wohnflaeche":
        return f"{data.get('floor_space','?')} m²"
    if field == "bewertung":
        return data.get("rating", "?")
    return "?"


def compare(html_files: list, as_json: bool = False):
    listings = []
    for f in html_files:
        with open(f, encoding="utf-8", errors="replace") as fh:
            listings.append(extract_listing(fh.read()))

    labels = [f"Inserat {i+1}" for i in range(len(listings))]
    cats   = [d.get("category", "allgemein") for d in listings]
    cat    = max(set(cats), key=cats.count)  # majority category

    # Define rows per category
    universal_rows = [
        ("Preis",        "preis"),
        ("Verkäufertyp", "verkaeufer"),
        ("Standort",     "standort"),
    ]
    if cat == "fahrzeuge":
        cat_rows = [
            ("Kilometerstand", "km"),
            ("Erstzulassung",  "ez"),
            ("TÜV/HU bis",     "tuev"),
            ("Schaden",        "schaden"),
            ("Getriebe",       "getriebe"),
            ("Emissionsklasse","emission"),
        ]
    elif cat == "immobilien":
        cat_rows = [
            ("Zimmer",         "zimmer"),
            ("Wohnfläche",     "wohnflaeche"),
        ]
    elif cat == "elektronik":
        cat_rows = [
            ("Zustand",        "zustand"),
        ]
    else:
        cat_rows = []

    all_rows = universal_rows + cat_rows + [("Bewertung", "bewertung")]

    if as_json:
        out = {
            "listings": [
                {k: v for k, v in d.items() if k not in ("_raw_attrs", "images")}
                for d in listings
            ],
            "duplicate_check": check_duplicates(listings),
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return

    # Text table
    col_w    = 20
    val_w    = 22
    header   = f"{'Merkmal':<{col_w}}" + "".join(f"  {lbl:<{val_w}}" for lbl in labels)
    sep      = "─" * (col_w + (val_w + 2) * len(listings))

    lines = ["# Kleinanzeigen Vergleich", f"Kategorie: **{cat}**", "", header, sep]

    for label, field in all_rows:
        values = [_row_value(d, field) for d in listings]
        line   = f"{label:<{col_w}}" + "".join(f"  {v:<{val_w}}" for v in values)
        lines.append(line)

    # Flags per listing
    lines.append("")
    lines.append("## Flags")
    for i, data in enumerate(listings):
        flags = data.get("flags", [])
        if flags:
            lines.append(f"**Inserat {i+1}:**")
            for f in flags:
                lines.append(f"  • {f}")

    # Duplicate check
    dup = check_duplicates(listings)
    lines.append("")
    if dup["is_duplicate"]:
        lines.append("## ⚠️  Duplikat-Warnung")
        lines.append("Diese Inserate beschreiben wahrscheinlich **dasselbe Objekt**,")
        lines.append("das zweimal inseriert wurde (möglicherweise Preis-Test durch Verkäufer).")
        if dup.get("km_difference") is not None:
            lines.append(f"KM-Differenz: {dup['km_difference']} km — {dup['matching_fields']} übereinstimmende Felder.")

    # Recommendation
    lines.append("")
    lines.append("## Kaufempfehlung")
    all_damaged = all(d.get("damage") for d in listings)
    if all_damaged and cat == "fahrzeuge":
        lines.append("Alle Inserate haben Schaden deklariert. Unabhängige Prüfung vor Kauf empfohlen.")
    else:
        ratings = [d.get("rating", "☆☆☆☆☆") for d in listings]
        best_i  = max(range(len(listings)), key=lambda i: ratings[i].count("★"))
        lines.append(f"Inserat {best_i+1} hat die beste Bewertung ({ratings[best_i]}).")
        if listings[best_i].get("seller_type") == "commercial":
            lines.append("Hinweis: Gewerblicher Verkäufer — Preisverhandlung eingeschränkt, aber Gewährleistung gilt.")

    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Compare Kleinanzeigen listings")
    parser.add_argument("html_files", nargs="+", help="HTML files to compare")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    if len(args.html_files) < 2:
        print("Need at least 2 HTML files to compare.")
        sys.exit(1)

    compare(args.html_files, as_json=args.json)


if __name__ == "__main__":
    main()
