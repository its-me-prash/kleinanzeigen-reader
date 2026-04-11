# kleinanzeigen-reader

A Claude skill that reads kleinanzeigen.de listings — cars, electronics, furniture, real estate, whatever — and pulls out the stuff that actually matters.

No Playwright. No API keys. No headless browsers. Just `curl` and some regex that knows where Kleinanzeigen hides its data.

---

## What it does

Drop a `kleinanzeigen.de` URL into Claude and you get back:

- Price, location, and all the category-specific fields (km, TÜV date, condition, rooms, etc.)
- Whether the seller is private or a commercial dealer — including a heuristic for dealers pretending to be private
- Red flags: declared damage, expired TÜV, suspiciously high mileage, defect listings
- Images pulled directly from the CDN
- Side-by-side comparison when you share multiple listings
- Duplicate detection — same item listed twice at different prices is a common seller trick

---

## How it actually works

Kleinanzeigen embeds all structured data in three places that never change, regardless of frontend redesigns.

**Schema.org JSON-LD** — a Google SEO requirement, so always present. Title, price, main image.

**`ad_attributes` in the GTM script** — every listing's attributes get packed into a pipe-separated string sent to Google Tag Manager:

```
km:95000|aussenfarbe:schwarz|schaden:t|power:163|tuevdate:2026-08|shift:manuell
```

The `schaden:t` flag (damage declared) lives here. On mobile it's invisible — you'd never know without looking at the raw HTML.

**The `li` field** — `"li":"0"` means private seller, `"li":"1"` means commercial dealer. Combined with the badge text in the HTML, this gives reliable dealer detection.

---

## Install as a Claude skill

```bash
cp -r kleinanzeigen-reader/ ~/.claude/skills/
```

Or upload via the Claude.ai skills interface.

---

## Use standalone (no Claude)

```bash
# Fetch a listing
curl -s -L \
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15" \
  -H "Referer: https://www.kleinanzeigen.de/" \
  "https://www.kleinanzeigen.de/s-anzeige/[slug]/[id]-216-8032" \
  > listing.html

# Extract
python3 scripts/extract.py listing.html

# JSON output
python3 scripts/extract.py listing.html --json

# Just the images
python3 scripts/extract.py listing.html --images

# Compare two listings
python3 scripts/compare.py listing1.html listing2.html
```

Zero external dependencies — stdlib only, Python 3.8+.

---

## Example output

```
## BMW E87 120d 163ps

Feld                    Wert
──────────────────────  ────────────────────────────────
Preis                   1.400 EUR
Verkäufertyp            ✅ Privat
Kilometerstand          380.001 km
TÜV/HU bis              ⚠️ nicht angegeben
Leistung                163 PS
Getriebe                manuell
Schaden                 ⚠️ JA

Flags:
  • SCHADEN deklariert (schaden:t)
  • 380.001 km — hohes Kilometerstand
  • TÜV wahrscheinlich abgelaufen

Gesamtbewertung: ★☆☆☆☆
```

---

## Supported categories

| Category | Detected by | What gets flagged |
|---|---|---|
| Vehicles | `km`, `fuel`, `power`, `marke` | Damage, TÜV, mileage, motor codes |
| Electronics | Brand keywords in title | Condition, defect flag, fraud signals |
| Real estate | `zimmer`, `wohnflaeche` | m²/room ratio, missing energy cert |
| Furniture | Keyword matching | Price vs. new value |
| General | Fallback | Basic structured output |

---

## Why not the existing scrapers?

There are a few Kleinanzeigen tools on GitHub already — [ek-scraper](https://github.com/jonasehrlich/ek-scraper), [ebay-kleinanzeigen-api](https://github.com/DanielWTE/ebay-kleinanzeigen-api), a [2024 Playwright version](https://github.com/infynnity/kleinanzeigen-scraper-python-playwright-2024). They work fine as search monitors, bots, and REST APIs. None are packaged as a Claude skill, and none extract the `ad_attributes` string or do dealer detection via the `li` field.

---

## Repo layout

```
kleinanzeigen-reader/
├── SKILL.md
├── README.md
├── scripts/
│   ├── extract.py
│   └── compare.py
└── references/
    ├── ad-attributes-fields.md
    └── categories/
        ├── fahrzeuge.md
        ├── elektronik.md
        └── immobilien-moebelhaushalt.md
```

---

## Limitations

- `kleinanzeigen.de` web URLs only — convert app share links first
- `ezdate`/`tuevdate` default to current month if seller left fields empty
- Not for bulk scraping — individual listing research only
- Python 3.8+

---

## Contributing

PRs welcome for more motor mappings, extended `ad_attributes` docs, electronics fraud patterns, price benchmarking, and n8n workflow nodes.

---

## License

MIT
