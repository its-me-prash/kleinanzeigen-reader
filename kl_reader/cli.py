#!/usr/bin/env python3
"""
kleinanzeigen-reader — cli.py

Command-line interface for analyzing kleinanzeigen.de listings.

Usage:
    kl-read "https://www.kleinanzeigen.de/s-anzeige/..."
    kl-read URL1 URL2          # compare mode
    kl-read URL --json         # raw JSON output
    kl-read URL --images DIR   # download images
    kl-read URL --no-images    # skip image download
"""

import sys
import os
import json
import argparse
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kl_reader.scraper   import fetch
from kl_reader.extractor import extract
from kl_reader.analyzer  import get_flags, get_rating
from kl_reader.comparator import compare, is_duplicate
from kl_reader.images    import download as download_images


# ── Terminal drawing helpers ──────────────────────────────────────────────────

W = 62

def box_top(title: str = ""):
    if title:
        pad = W - len(title) - 2
        lpad = pad // 2
        rpad = pad - lpad
        print(f"╔{'═' * lpad} {title} {'═' * rpad}╗")
    else:
        print(f"╔{'═' * W}╗")

def box_bot():
    print(f"╚{'═' * W}╝")

def box_row(label: str, value: str, flag: str = ""):
    entry = f"  {label:<20} {value}"
    if flag:
        entry += f"  {flag}"
    # truncate if too long
    if len(entry) > W:
        entry = entry[:W - 1]
    print(f"║{entry:<{W}}║")

def box_sep():
    print(f"╠{'═' * W}╣")

def box_blank():
    print(f"║{' ' * W}║")

def section(title: str):
    print(f"\n  {title}")
    print(f"  {'─' * (W - 2)}")

def flag_icon(level: str) -> str:
    return {"crit": "🔴", "warn": "🟡", "info": "🔵"}.get(level, "")

def stars(n: int) -> str:
    return "★" * n + "☆" * (5 - n)

def fmt_km(s: str) -> str:
    try:
        return f"{int(s):,} km".replace(",", ".")
    except (ValueError, TypeError):
        return s or "—"

def fmt_price(data: dict) -> str:
    p = data.get("price_exact") or data.get("price_raw", "")
    if not p:
        return "—"
    try:
        return f"{int(float(p)):,} €".replace(",", ".")
    except (ValueError, TypeError):
        return f"{p} €"

def seller_display(data: dict) -> str:
    label = data.get("seller_label", "Unbekannt")
    icon  = "✅" if data.get("seller_type") == "private" else "⚠️"
    extra = " (mögl. Händler)" if data.get("undeclared_dealer") else ""
    return f"{icon} {label}{extra}"


# ── Single listing output ─────────────────────────────────────────────────────

def print_listing(data: dict, flags: list, rating: int, images_saved: list):
    cat = data.get("category", "allgemein")

    box_top("KLEINANZEIGEN READER")
    box_blank()
    box_row("Titel", (data.get("title") or "—")[:38])
    box_row("Kategorie", cat)
    box_row("Verkäufer", seller_display(data))
    box_row("Preis", fmt_price(data))
    box_row("Standort", f"{data.get('plz','')} {data.get('city','—')}".strip())

    if cat == "fahrzeuge":
        box_sep()
        box_row("Kilometerstand", fmt_km(data.get("km", "")))
        box_row("Erstzulassung",  data.get("ez_date", "—"))
        box_row("TÜV/HU bis",     data.get("tuev", "") or "⚠️ fehlt")
        box_row("Leistung",       f"{data.get('power_ps', '—')} PS")
        box_row("Kraftstoff",     data.get("fuel", "—"))
        box_row("Getriebe",       data.get("gearbox", "—"))
        box_row("Aussenfarbe",    data.get("color", "—"))
        box_row("Innenraum",      data.get("interior", "—"))
        box_row("Schaden",        "⚠️  JA" if data.get("damage") else "✅ Nein")
        box_row("Emissionsklasse",data.get("emission", "—"))

    elif cat == "immobilien":
        box_sep()
        box_row("Zimmer",     data.get("rooms", "—"))
        box_row("Wohnfläche", f"{data.get('floor_m2', '—')} m²")
        box_row("Kaltmiete",  f"{data.get('cold_rent', '—')} €/Mo")

    elif cat == "elektronik":
        box_sep()
        box_row("Zustand", data.get("condition", "—"))
        box_row("Defekt",  "⚠️  JA" if data.get("defect") else "✅ Nein")

    box_sep()
    box_row("Bewertung", stars(rating))
    box_row("Bilder",    str(len(data.get("images", []))) + " gefunden" +
            (f", {len(images_saved)} gespeichert" if images_saved else ""))
    box_blank()
    box_bot()

    # Flags
    if flags:
        section("⚠️  FLAGS")
        for level, msg in flags:
            print(f"    {flag_icon(level)}  {msg}")

    # Description
    desc = data.get("description", "")
    if desc:
        section("📝  BESCHREIBUNG")
        # Word-wrap at 58 chars
        words = desc.split()
        line, lines = "", []
        for w in words:
            if len(line) + len(w) + 1 > 58:
                lines.append(line)
                line = w
            else:
                line = f"{line} {w}".strip()
        if line:
            lines.append(line)
        for l in lines[:6]:  # max 6 lines
            print(f"    {l}")
        if len(lines) > 6:
            print(f"    … ({len(lines) - 6} weitere Zeilen)")

    # Images
    if images_saved:
        section("🖼️  BILDER GESPEICHERT")
        for p in images_saved:
            print(f"    {p}")
    elif data.get("images"):
        section("🖼️  BILD-URLs")
        for u in data["images"][:3]:
            print(f"    {u}")
        if len(data["images"]) > 3:
            print(f"    … +{len(data['images']) - 3} weitere")

    print()


# ── Comparison output ─────────────────────────────────────────────────────────

def print_comparison(results: list):
    n = len(results)
    col = 20

    section(f"VERGLEICH — {n} Inserate")

    def row(label, fn):
        vals = [fn(r["data"]) for r in results]
        line = f"  {label:<{col}}" + "".join(f"  {v:<{col}}" for v in vals)
        print(line[:W + 10])

    headers = "  " + " " * col + "".join(f"  {'Inserat ' + str(i+1):<{col}}" for i in range(n))
    print(headers)
    print("  " + "─" * (col + (col + 2) * n))

    row("Preis",         fmt_price)
    row("Verkäufer",     lambda d: seller_display(d)[:col])
    row("Kilometerstand",lambda d: fmt_km(d.get("km", "")))
    row("TÜV/HU bis",    lambda d: d.get("tuev", "—") or "⚠️ fehlt")
    row("Schaden",       lambda d: "⚠️  JA" if d.get("damage") else "✅ Nein")
    row("Getriebe",      lambda d: d.get("gearbox", "—"))
    row("Emissionsklasse",lambda d: d.get("emission", "—"))
    row("Bewertung",     lambda d: stars(d.get("_rating", 3)))
    row("Standort",      lambda d: f"{d.get('plz','')} {d.get('city','')}"[:col])

    # Duplicate check
    if n >= 2:
        dup = is_duplicate(results[0]["data"], results[1]["data"])
        if dup["is_duplicate"]:
            print()
            print("  ⚠️  DUPLIKAT erkannt — wahrscheinlich dasselbe Objekt zweimal inseriert")
            if dup.get("km_diff") is not None:
                print(f"     KM-Differenz: {dup['km_diff']} km — {dup['matching_fields']} übereinstimmende Felder")

    # Recommendation
    print()
    ratings = [r["data"].get("_rating", 3) for r in results]
    best    = max(range(n), key=lambda i: ratings[i])
    print(f"  → Inserat {best + 1} hat die beste Bewertung ({stars(ratings[best])})")
    print()


# ── Main entry point ──────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        prog="kl-read",
        description="Analyze kleinanzeigen.de listings — dealer detection, red flags, comparison.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  kl-read "https://www.kleinanzeigen.de/s-anzeige/bmw-120d/12345-216-8032"
  kl-read URL1 URL2                   compare two listings
  kl-read URL --json                  raw JSON output
  kl-read URL --images ./bilder       download images to folder
  kl-read URL --no-images --json      JSON without image download
        """,
    )
    parser.add_argument("urls", nargs="+", help="One or more kleinanzeigen.de URLs")
    parser.add_argument("--json",      action="store_true", help="Output raw JSON")
    parser.add_argument("--images",    metavar="DIR",       help="Download images to DIR")
    parser.add_argument("--no-images", action="store_true", help="Skip image download")
    parser.add_argument("--output",    "-o", metavar="FILE",help="Save JSON report to file")
    parser.add_argument("--full-size", action="store_true", help="Download full-size images")

    args = parser.parse_args()

    results = []
    exit_code = 0

    for url in args.urls:
        # Fetch
        fetch_result = fetch(url)
        if not fetch_result["success"]:
            print(f"  ✗ Fetch failed: {fetch_result['error']}", file=sys.stderr)
            exit_code = 1
            continue

        # Extract
        data = extract(fetch_result["html"])

        # Analyze
        flags  = get_flags(data)
        rating = get_rating(data, flags)
        data["_rating"] = rating

        # Images
        images_saved = []
        if not args.no_images and data.get("images"):
            img_dir  = args.images or os.path.join(tempfile.gettempdir(), "kl_images")
            img_size = "full" if args.full_size else "medium"
            images_saved = download_images(data["images"], img_dir, size=img_size)

        results.append({"url": url, "data": data, "flags": flags,
                        "rating": rating, "images_saved": images_saved})

    if not results:
        sys.exit(exit_code)

    # Output
    if args.json or args.output:
        out = [
            {
                "url": r["url"],
                "data": {k: v for k, v in r["data"].items() if k != "_attrs"},
                "flags": r["flags"],
                "rating": r["rating"],
                "images_saved": r["images_saved"],
            }
            for r in results
        ]
        out_str = json.dumps(out if len(out) > 1 else out[0], indent=2, ensure_ascii=False)
        if args.output:
            with open(args.output, "w") as f:
                f.write(out_str)
            print(f"Report saved to {args.output}")
        if args.json:
            print(out_str)
    elif len(results) == 1:
        r = results[0]
        print_listing(r["data"], r["flags"], r["rating"], r["images_saved"])
    else:
        for r in results:
            print_listing(r["data"], r["flags"], r["rating"], r["images_saved"])
        print_comparison(results)

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
