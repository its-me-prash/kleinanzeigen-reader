# Kleinanzeigen `ad_attributes` Field Reference

All known field names found in the `ad_attributes` GTM string.
Format: `field_name:value|field_name:value|...`

## Vehicle Fields

| Field | Description | Example Values |
|---|---|---|
| `km` | Kilometre reading (no formatting) | `380001` |
| `ezdate` | Erstzulassung (first registration) | `2005-03`, `2019-11` |
| `tuevdate` | TÜV/HU valid until | `2026-06` |
| `power` | Engine power in PS | `163`, `177`, `306` |
| `fuel` | Fuel type | `diesel`, `benzin`, `elektro`, `hybrid`, `lpg`, `cng` |
| `shift` | Gearbox | `manuell`, `automatik`, `halbautomatik` |
| `marke` | Brand (lowercase) | `bmw`, `vw`, `audi`, `mercedes`, `toyota` |
| `model` | Model | `1er`, `golf`, `a4`, `e-klasse` |
| `typ` | Body type | `kleinwagen`, `kombi`, `limousine`, `suv`, `cabrio`, `coupe`, `van`, `andere` |
| `anzahl_tueren` | Number of doors | `2_3`, `4_5` |
| `aussenfarbe` | Exterior colour | `schwarz`, `weiss`, `blau`, `rot`, `grau`, `silber`, `gruen`, `braun`, `beige`, `orange`, `gold`, `violett` |
| `material_innenausstattung` | Interior material | `stoff`, `volleder`, `teillederleder`, `alcantara`, `kunstleder`, `andere` |
| `schadstoffklasse` | Emission class | `euro6`, `euro5`, `euro4`, `euro3`, `euro2` |
| `umweltplakette` | German emissions sticker | `4_gruen`, `3_gelb`, `2_rot` |
| `ausstattung` | Equipment (pipe-separated within value) | `schiebedach`, `xenon`, `navi`, `bluetooth`, `sitzhzg` |

## Damage & Condition

| Field | Description | Values |
|---|---|---|
| `schaden` | Damage declared | `t` = yes (⚠️), `f` = no |
| `Fahrzeugzustand` | Vehicle condition (in DFP block) | `ja` = damage, `nein` = none |

**Important:** `schaden:t` is often not visible in the listing's main UI on mobile.
It only appears in the raw HTML's GTM tracking data. Always check this field.

## Listing Meta Fields (in DFP block)

| Field | Description |
|---|---|
| `ExactPreis` | Exact asking price (EUR, no formatting) |
| `Kilometerstand` | KM reading (same as `km` but from DFP) |
| `Erstzulassung` | EZ date (same as `ezdate`) |
| `HU_bis` | TÜV valid until (same as `tuevdate`) |
| `Marke` | Brand (capitalized) |
| `Modell` | Model |
| `Getriebe` | Gearbox (`manuell`, `automatik`) |
| `Fahrzeugtyp` | Body type |
| `Aussenfarbe` | Exterior colour |
| `Leistung` | PS |
| `Kraftstoffart` | Fuel type |

## Known Quirks

1. **EZ date defaults to listing date** if seller leaves it blank.
   Cross-check with `tuevdate` — if both equal current month, both are likely unfilled.

2. **`km` may be rounded** — sellers sometimes round to nearest 1000 or 10000.

3. **`tuevdate` = `2026-04` with listing in April 2026** = TÜV already expired
   (shown as "abgelaufen" in UI) OR seller didn't fill it in.

4. **`ausstattung` field** can contain a list like `xenon|navi|schiebedach` —
   split on `|` after extracting the outer field.

---

## Hidden / API fields (page JSON, not the rendered UI)

Confirmed against the official Android app v2026.31.2 — see `mobile-api.md` for the full
CAPI map. `extractor._hidden_fields()` pulls these out of the web page when present.

| Field | Meaning |
|---|---|
| `latitude` / `longitude` | **Exact** coordinates (UI shows only an approximate radius circle) |
| `creationDate` / `startDateTime` / `activationDate` | Precise post / (re)activation timestamps |
| `userSince` (`user-since`) | Seller member-since date |
| `posterType` | `PRIVATE` / `COMMERCIAL` |
| `priceType` | `FIXED` / `NEGOTIABLE` (VB) / `GIVE_AWAY` (zu verschenken) / `ON_REQUEST` |
| `originalPrice` / `originalPriceInCents` | Pre-reduction price on discounted ads → `signals.price_reduction()` |
| `storeId` | Pro-store id (→ `api/stores/{storeId}`) |
| `imprint` | Commercial legal imprint (Impressum) |
| `contactName` / `phoneNumber` | Seller contact (do not store/repeat — personal data) |

## Ad status enum

`status` ∈ `ACTIVE` · `PAUSED` · `RESERVED` · `EXPIRED` · `DELETED` · `BLOCKED`.
Only `ACTIVE` (and reserved, with a badge) ads are publicly reachable. Detect via
`signals.detect_status()`; reserved ads also expose `RESERVED_BUYER_MESSAGE` /
`RESERVED_SELLER_MESSAGE`.

## Popularity counters (public, no login)

| Signal | Source |
|---|---|
| View count | web `s-vac-inc-get.json?adId=` → `numVisits` · CAPI `api/v2/counters/ads/vip/{adId}` |
| Watch/favourite count | CAPI `api/v2/counters/ads/watchlist` |

High views + old `creationDate` = stale/overpriced → negotiation leverage.
