"""
kleinanzeigen-reader — comparator.py

Side-by-side comparison of multiple listings with duplicate detection.
"""

from typing import Optional


def is_duplicate(a: dict, b: dict) -> dict:
    """Check if two listings are likely the same item re-listed."""
    cat = a.get("category", "allgemein")

    if cat == "fahrzeuge":
        fields = ("color", "gearbox", "fuel", "power_ps", "emission", "interior", "brand")
    elif cat == "immobilien":
        fields = ("rooms", "floor_m2", "plz", "prop_type")
    elif cat == "elektronik":
        fields = ("brand", "model", "condition", "plz")
    else:
        fields = ("city", "plz", "seller_type")

    matches = sum(1 for f in fields if a.get(f) and a.get(f) == b.get(f))

    try:
        km_diff = abs(int(a.get("km", 0)) - int(b.get("km", 0)))
    except (ValueError, TypeError):
        km_diff = 9999

    same_city   = a.get("city", "x") == b.get("city", "y")
    same_damage = a.get("damage") == b.get("damage")

    is_dup = (matches >= 4 and km_diff < 1000 and same_damage)

    return {
        "is_duplicate": is_dup,
        "matching_fields": matches,
        "km_diff": km_diff if cat == "fahrzeuge" else None,
    }


def compare(listings: list) -> dict:
    """
    Compare N listings. Returns structured comparison data.
    """
    cat = listings[0].get("category", "allgemein") if listings else "allgemein"

    dup = None
    if len(listings) >= 2:
        dup = is_duplicate(listings[0], listings[1])

    return {
        "category": cat,
        "listings": listings,
        "duplicate": dup,
        "count": len(listings),
    }
