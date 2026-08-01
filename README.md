<div align="center">

# kleinanzeigen-reader

**CLI tool · Claude Skill · Zero dependencies**

Read and analyze any [kleinanzeigen.de](https://kleinanzeigen.de) listing from your terminal or from Claude — cars, electronics, real estate, furniture. Dealer detection, hidden damage flags, duplicate listings, image download.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://python.org)
[![Claude Skill](https://img.shields.io/badge/Claude-Skill-blueviolet.svg)](claude-skill/SKILL.md)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](requirements.txt)

[English](#english) · [Deutsch](#deutsch) · [Français](#français)

</div>

---

<a name="english"></a>
## English

### Install

```bash
git clone https://github.com/its-me-prash/kleinanzeigen-reader.git
cd kleinanzeigen-reader
pip install -e .          # installs kl-read CLI globally
```

Or run without installing:

```bash
python -m kl_reader "https://www.kleinanzeigen.de/s-anzeige/..."
```

### Usage

```bash
# Analyze a single listing
kl-read "https://www.kleinanzeigen.de/s-anzeige/bmw-e87-120d/12345-216-8032"

# Compare two listings
kl-read URL1 URL2

# JSON output
kl-read URL --json

# Download images
kl-read URL --images ./photos

# Save report
kl-read URL --output report.json
```

### Output

```
╔══════════════════════════════════════════════════════════════╗
║                   KLEINANZEIGEN READER                       ║
╠══════════════════════════════════════════════════════════════╣
║  Titel               BMW E87 120d 163ps                      ║
║  Kategorie           fahrzeuge                               ║
║  Verkäufer           ✅ Privat                               ║
║  Preis               1.400 €                                 ║
║  Standort            79395 Neuenburg am Rhein                ║
╠══════════════════════════════════════════════════════════════╣
║  Kilometerstand      380.001 km                              ║
║  TÜV/HU bis          ⚠️ fehlt                                ║
║  Leistung            163 PS                                  ║
║  Kraftstoff          diesel                                  ║
║  Getriebe            manuell                                 ║
║  Schaden             ⚠️  JA                                  ║
║  Emissionsklasse     euro4                                   ║
╠══════════════════════════════════════════════════════════════╣
║  Bewertung           ★☆☆☆☆                                   ║
╚══════════════════════════════════════════════════════════════╝

⚠️  FLAGS
    🔴  SCHADEN deklariert (schaden:t)
    🟡  Sehr hoher Kilometerstand: 380.001 km
    🟡  TÜV-Datum = EZ-Datum — wahrscheinlich abgelaufen
    🔴  Motor: N47D20A — Steuerketten-Rückruf — prüfen lassen
```

### How it works

Kleinanzeigen embeds all structured data in three places that never go away regardless of frontend redesigns:

**1. Schema.org JSON-LD** — Google SEO requirement, always present. Title, price, main image.

**2. `ad_attributes` GTM string** — every listing's attributes packed as pipe-separated values sent to Google Tag Manager:
```
km:380001|aussenfarbe:blau|schaden:t|power:163|tuevdate:2026-04|shift:manuell
```
The `schaden:t` damage flag lives here — invisible in the mobile UI without looking at raw HTML.

**3. `li` field** — `"li":"0"` = private seller, `"li":"1"` = commercial dealer. Confirmed by the badge text in HTML.

### Features

| Feature | Details |
|---|---|
| Dealer detection | `li` field + badge text + undeclared dealer heuristic |
| Damage flag | `schaden:t` from hidden GTM string |
| Motor ID | BMW N47/M47, known chain/belt issues |
| Duplicate detection | Same car listed twice at different prices |
| Image download | Direct from CDN — up to **1600×1096** (`$_57`) |
| Hidden fields | Exact GPS, member-since, price type, native price reduction, status |
| Signals | View counter, seller portfolio, reserved/sold status, `PriceTracker` |
| Authenticated mode | Bring your own session → 👀 views + ⭐ watchers for any ad, full ad JSON, your own paused ads |
| Categories | Cars, electronics, real estate, furniture, general |
| Output formats | Terminal box UI, JSON, file report |

**New in v2.2** — an optional **authenticated mode** (`Session`, bring-your-own-token): with your
own kleinanzeigen.de session you read what the platform serves any logged-in user — visitor/watch
counts for **any** ad (no starring), full ad JSON, and your own paused listings. Nothing is read
from your browser on disk; you pass the token in. See `references/mobile-api.md` §8.

**v2.1** — reverse-engineering of the official Android app (`references/mobile-api.md`): larger
images (`$_57` = 1600×1096), hidden fields (exact lat/long, `userSince`, `priceType`, native
`originalPrice`), demand signals (`view_counter`), seller portfolios, reserved/sold detection, and
a local `PriceTracker`. Optional `curl_cffi` transport (Chrome-TLS) is auto-used when installed;
the stdlib fallback keeps it zero-dependency.

### Use as a Python library

```python
from kl_reader import fetch, extract, get_flags, get_rating

result = fetch("https://www.kleinanzeigen.de/s-anzeige/.../12345-216-8032")
data   = extract(result["html"])
flags  = get_flags(data)
rating = get_rating(data, flags)

print(data["damage"])       # True/False
print(data["seller_type"])  # "private" / "commercial"
print(data["km"])           # "380001"
```

### Install as Claude Skill

```bash
cp -r claude-skill/ ~/.claude/skills/kleinanzeigen-reader/
```

Then in Claude: just paste any kleinanzeigen.de URL.

---

<a name="deutsch"></a>
## Deutsch

### Installation

```bash
git clone https://github.com/its-me-prash/kleinanzeigen-reader.git
cd kleinanzeigen-reader
pip install -e .
```

### Verwendung

```bash
kl-read "https://www.kleinanzeigen.de/s-anzeige/..."
kl-read URL1 URL2           # Vergleich
kl-read URL --json          # JSON-Ausgabe
kl-read URL --images ./fotos
```

### Was erkannt wird

- Privat vs. Gewerblich — inkl. Erkennung undeklarierten Händler
- `schaden:t` — Schaden deklariert, oft in der mobilen Ansicht unsichtbar
- Abgelaufener oder fehlender TÜV
- BMW Motor-Identifikation (M47N2 vs. N47 — Steuerketten-Rückruf)
- Duplikat-Erkennung: selbes Fahrzeug zweimal zu verschiedenen Preisen inseriert
- Bilder direkt vom CDN

### Als Claude-Skill installieren

```bash
cp -r claude-skill/ ~/.claude/skills/kleinanzeigen-reader/
```

---

<a name="français"></a>
## Français

### Installation

```bash
git clone https://github.com/its-me-prash/kleinanzeigen-reader.git
cd kleinanzeigen-reader
pip install -e .
```

### Utilisation

```bash
kl-read "https://www.kleinanzeigen.de/s-anzeige/..."
kl-read URL1 URL2           # comparaison
kl-read URL --json
kl-read URL --images ./photos
```

### Ce qui est détecté

- Vendeur particulier ou professionnel — avec détection des marchands non déclarés
- `schaden:t` — dommages déclarés, souvent invisible sur mobile
- Contrôle technique expiré ou manquant
- Identification du moteur BMW (N47 vs M47 — problème de chaîne de distribution)
- Doublon : même véhicule listé deux fois à des prix différents
- Images téléchargées directement depuis le CDN

### Installer comme skill Claude

```bash
cp -r claude-skill/ ~/.claude/skills/kleinanzeigen-reader/
```

---

## Repo structure

```
kleinanzeigen-reader/
├── kl_reader/
│   ├── __init__.py         public API
│   ├── __main__.py         python -m kl_reader entry
│   ├── cli.py              terminal UI
│   ├── scraper.py          HTTP fetch with mobile UA
│   ├── extractor.py        JSON-LD + GTM + DFP parsing
│   ├── analyzer.py         flags, motor ID, star rating
│   ├── comparator.py       multi-listing comparison
│   ├── images.py           CDN image downloader
│   ├── signals.py          view counter, portfolio, status, PriceTracker
│   └── auth.py             authenticated mode (bring your own session)
├── references/
│   ├── mobile-api.md       app CAPI map, auth scheme, hidden fields (RE)
│   └── ad-attributes-fields.md
├── claude-skill/
│   ├── SKILL.md            Claude skill instructions
│   └── kl_reader/          bundled package (copy of above)
├── tests/
│   └── test_extractor.py   16 unit tests
├── setup.py
├── requirements.txt        (empty — zero deps)
├── CLAUDE.md               auto-loaded by Claude Code
└── LICENSE
```

## Related

- [fb-marketplace-analyzer](https://github.com/its-me-prash/fb-marketplace-analyzer) — same approach for Facebook Marketplace
- [vag-connect-ha](https://github.com/its-me-prash/vag-connect-ha) — VAG vehicle Home Assistant integration

## License

MIT
