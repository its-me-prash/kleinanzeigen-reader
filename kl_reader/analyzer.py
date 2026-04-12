"""
kleinanzeigen-reader — analyzer.py

Applies category-specific analysis rules, generates red flags and a star rating.
"""

from typing import Optional


# ── BMW motor mapping ─────────────────────────────────────────────────────────

_BMW_MOTORS = [
    # (ps_min, ps_max, year_max_excl, code, drive, risk, note)
    (160, 165, 2008, "M47N2D20", "belt",  "low",  "Zahnriemen — robust"),
    (160, 165, 2012, "N47D20A",  "chain", "high", "Steuerketten-Rückruf — prüfen lassen"),
    (175, 180, 2012, "N47D20C",  "chain", "high", "Steuerkette — selbes Risiko wie N47A"),
    (120, 125, 2008, "M47N2D20", "belt",  "low",  "118d — robuster Zahnriemen"),
]

def identify_bmw_motor(ps: str, ez_date: str) -> Optional[dict]:
    """Identify BMW motor from PS and registration year."""
    try:
        ps_int = int(ps)
        year = int(ez_date[:4]) if len(ez_date) >= 4 else 0
    except (ValueError, TypeError):
        return None

    if year == 0:
        return None

    for ps_min, ps_max, year_max, code, drive, risk, note in _BMW_MOTORS:
        if ps_min <= ps_int <= ps_max and year < year_max:
            return {"code": code, "drive": drive, "risk": risk, "note": note}

    return None


# ── Flag detection ────────────────────────────────────────────────────────────

def get_flags(data: dict) -> list:
    flags = []
    cat = data.get("category", "allgemein")

    # Universal
    if data.get("seller_type") == "commercial":
        flags.append(("info", "Gewerblicher Verkäufer — gesetzliche Gewährleistung gilt (§ 475 BGB)"))
    if data.get("undeclared_dealer"):
        flags.append(("warn", "Möglicherweise undeklarierten Händler — kommerzielle Sprache erkannt"))

    # Vehicle
    if cat == "fahrzeuge":
        if data.get("damage"):
            flags.append(("crit", "SCHADEN deklariert (schaden:t)"))

        try:
            km = int(data.get("km", 0))
            if km > 300_000:
                flags.append(("warn", f"Sehr hoher Kilometerstand: {km:,} km".replace(",", ".")))
            elif km > 200_000:
                flags.append(("info", f"Hoher Kilometerstand: {km:,} km".replace(",", ".")))
        except (ValueError, TypeError):
            pass

        tuev = data.get("tuev", "")
        ez   = data.get("ez_date", "")
        if tuev and tuev == ez:
            flags.append(("warn", "TÜV-Datum = EZ-Datum — wahrscheinlich nicht ausgefüllt (abgelaufen)"))
        elif not tuev:
            flags.append(("warn", "Kein TÜV-Datum angegeben"))

        # BMW motor check
        brand = data.get("brand", "").lower()
        if brand == "bmw":
            motor = identify_bmw_motor(data.get("power_ps", ""), data.get("ez_date", ""))
            if motor:
                if motor["risk"] == "high":
                    flags.append(("crit", f"Motor: {motor['code']} — {motor['note']}"))
                else:
                    flags.append(("info", f"Motor: {motor['code']} — {motor['note']}"))

    # Electronics
    if cat == "elektronik":
        if data.get("defect"):
            flags.append(("crit", "Als defekt/Bastlerware inseriert"))
        if data.get("condition") in ("akzeptabel", "defekt"):
            flags.append(("warn", f"Zustand: {data.get('condition')}"))

    return flags


# ── Star rating ───────────────────────────────────────────────────────────────

def get_rating(data: dict, flags: list) -> int:
    """Return rating 1-5."""
    score = 3
    cat = data.get("category", "allgemein")

    if cat == "fahrzeuge":
        try:
            km = int(data.get("km", 0))
            if km < 100_000:   score += 1
            elif km > 250_000: score -= 1
        except (ValueError, TypeError):
            pass
        if data.get("damage"): score -= 2
        tuev = data.get("tuev", "")
        ez   = data.get("ez_date", "")
        if tuev == ez and tuev: score -= 1

    crits = sum(1 for level, _ in flags if level == "crit")
    score -= crits

    if data.get("undeclared_dealer"): score -= 1

    return max(1, min(5, score))
