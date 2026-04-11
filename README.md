<div align="center">

# kleinanzeigen-reader

**Claude skill · Python scripts · Zero dependencies**

Read, analyze and compare any [kleinanzeigen.de](https://kleinanzeigen.de) listing from Claude or the command line — cars, electronics, real estate, furniture. Extracts hidden GTM data, detects dealers, flags damage and duplicates.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://python.org)
[![Claude Skill](https://img.shields.io/badge/Claude-Skill-orange.svg)](SKILL.md)

[English](#english) · [Deutsch](#deutsch) · [Français](#français)

</div>

---

<a name="english"></a>
## English

A Claude skill that reads kleinanzeigen.de listings and pulls out the data that actually matters — including fields that are invisible in the mobile UI.

No Playwright. No API keys. No headless browsers. Just `curl` and regex that knows where Kleinanzeigen hides its data.

### What it does

- **Structured data** — price, km, TÜV date, condition, rooms, whatever the category needs
- **Dealer detection** — private vs. commercial, including undeclared dealers using commercial language
- **Red flags** — declared damage (`schaden:t`), expired TÜV, high mileage, defect items
- **Images** — pulled directly from the CDN at full resolution
- **Comparison** — side-by-side table for multiple listings
- **Duplicate detection** — same item listed twice at different prices

### How it works

Kleinanzeigen embeds all structured data in three places that survive any frontend redesign.

**1. Schema.org JSON-LD** — Google SEO requirement, always present. Title, price, main image.

**2. `ad_attributes` GTM string** — every listing's attributes packed as pipe-separated values sent to Google Tag Manager:
```
km:95000|aussenfarbe:schwarz|schaden:t|power:163|tuevdate:2026-08|shift:manuell
```
The `schaden:t` damage flag lives here — invisible on mobile without looking at raw HTML.

**3. `li` field** — `"li":"0"` = private seller, `"li":"1"` = commercial dealer.

### Install as Claude skill

```bash
cp -r kleinanzeigen-reader/ ~/.claude/skills/
```

### Standalone usage

```bash
# Fetch
curl -s -L \
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15" \
  -H "Referer: https://www.kleinanzeigen.de/" \
  "https://www.kleinanzeigen.de/s-anzeige/[slug]/[id]-216-8032" \
  > listing.html

python3 scripts/extract.py listing.html          # human output
python3 scripts/extract.py listing.html --json   # JSON
python3 scripts/extract.py listing.html --images # image URLs only
python3 scripts/compare.py listing1.html listing2.html
```

### Supported categories

| Category | Detected by | Flags |
|---|---|---|
| Vehicles (`fahrzeuge`) | `km`, `fuel`, `power`, `marke` | Damage, TÜV, mileage, motor code |
| Electronics (`elektronik`) | Brand keywords | Condition, defect, fraud signals |
| Real estate (`immobilien`) | `zimmer`, `wohnflaeche` | m²/room, energy certificate |
| Furniture (`moebelhaushalt`) | Keyword matching | Price vs. new value |
| General (`allgemein`) | Fallback | Basic structured output |

---

<a name="deutsch"></a>
## Deutsch

Ein Claude-Skill zum Lesen von kleinanzeigen.de-Inseraten — Autos, Elektronik, Immobilien, Möbel. Extrahiert versteckte GTM-Daten, erkennt Händler, zeigt Schäden und Duplikate.

Kein Playwright. Keine API-Schlüssel. Nur `curl` und Regex.

### Was er macht

- Preis, km, TÜV, Zustand und alle kategoriespezifischen Felder
- Privat vs. Gewerblich — inkl. Erkennung undeklarierten Händler
- Red Flags: `schaden:t`, abgelaufener TÜV, hoher Kilometerstand
- Bilder direkt vom CDN
- Vergleichstabelle für mehrere Inserate
- Duplikat-Erkennung (selbes Fahrzeug zweimal inseriert)

### Als Claude-Skill installieren

```bash
cp -r kleinanzeigen-reader/ ~/.claude/skills/
```

### Standalone verwenden

```bash
curl -s -L \
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15" \
  -H "Referer: https://www.kleinanzeigen.de/" \
  "https://www.kleinanzeigen.de/s-anzeige/[slug]/[id]-216-8032" \
  > inserat.html

python3 scripts/extract.py inserat.html
python3 scripts/compare.py inserat1.html inserat2.html
```

---

<a name="français"></a>
## Français

Un skill Claude pour lire les annonces kleinanzeigen.de — voitures, électronique, immobilier, meubles. Extrait les données GTM cachées, détecte les marchands et signale les doublons.

Pas de Playwright. Pas de clé API. Juste `curl`.

### Ce que ça fait

- Prix, km, contrôle technique, état et tous les champs spécifiques à la catégorie
- Particulier vs. professionnel — avec détection des marchands non déclarés
- Signaux d'alerte : `schaden:t`, CT expiré, kilométrage élevé
- Images depuis le CDN
- Comparaison côte à côte + détection de doublons

### Installation comme skill Claude

```bash
cp -r kleinanzeigen-reader/ ~/.claude/skills/
```

---

## File structure

```
kleinanzeigen-reader/
├── CLAUDE.md                             ← auto-loaded by Claude Code
├── SKILL.md                              ← Claude skill instructions
├── README.md                             ← this file
├── scripts/
│   ├── extract.py                        ← single listing extractor
│   └── compare.py                        ← comparison + duplicate detection
└── references/
    ├── ad-attributes-fields.md
    └── categories/
        ├── fahrzeuge.md
        ├── elektronik.md
        └── immobilien-moebelhaushalt.md
```

## Limitations

- `kleinanzeigen.de` web URLs only — convert app share links first
- `ezdate`/`tuevdate` default to current month when seller left fields empty
- Individual listing research only, not bulk scraping
- Python 3.8+

## Contributing

PRs welcome: more motor mappings, extended `ad_attributes` docs, electronics fraud patterns, price benchmarking, n8n workflow nodes.

## License

MIT
