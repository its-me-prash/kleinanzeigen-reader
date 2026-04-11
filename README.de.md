# kleinanzeigen-reader

Ein Claude-Skill, der kleinanzeigen.de-Inserate liest — Autos, Elektronik, Möbel, Immobilien — und die Informationen rausfiltert, die wirklich relevant sind.

Kein Playwright. Keine API-Schlüssel. Kein Headless Browser. Nur `curl` und etwas Regex, das weiss wo Kleinanzeigen seine Daten versteckt.

---

## Was er macht

Eine `kleinanzeigen.de`-URL in Claude einfügen, und zurück kommt:

- Preis, Standort und alle kategoriespezifischen Felder (km, TÜV-Datum, Zustand, Zimmeranzahl usw.)
- Ob der Verkäufer privat oder gewerblich ist — inklusive Erkennung von Händlern, die als Private auftreten
- Red Flags: deklarierter Schaden, abgelaufener TÜV, auffällig hoher Kilometerstand, Bastlerware
- Bilder direkt vom Kleinanzeigen-CDN
- Vergleichstabelle bei mehreren Inseraten
- Duplikat-Erkennung — dasselbe Fahrzeug zweimal inseriert, einmal günstiger, ist ein klassischer Verkäufertrick

---

## Wie es funktioniert

Kleinanzeigen bettet strukturierte Daten an drei Stellen ein, die sich auch nach Frontend-Redesigns nie ändern.

**Schema.org JSON-LD** — Google-SEO-Pflicht, also immer vorhanden. Titel, Preis, Hauptbild.

**`ad_attributes` im GTM-Script** — alle Fahrzeugattribute werden als Pipe-getrennter String an Google Tag Manager gesendet:

```
km:95000|aussenfarbe:schwarz|schaden:t|power:163|tuevdate:2026-08|shift:manuell
```

Das `schaden:t`-Flag (Schaden vorhanden) steckt genau hier. In der mobilen Ansicht ist es unsichtbar — ohne Blick ins rohe HTML weiss man es nicht.

**Das `li`-Feld** — `"li":"0"` = Privatverkäufer, `"li":"1"` = Gewerblicher Händler. In Kombination mit dem Badge-Text im HTML ergibt das eine zuverlässige Händler-Erkennung.

---

## Als Claude-Skill installieren

```bash
cp -r kleinanzeigen-reader/ ~/.claude/skills/
```

Oder über die Claude.ai-Skills-Oberfläche hochladen.

---

## Standalone verwenden (ohne Claude)

```bash
# Inserat herunterladen
curl -s -L \
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15" \
  -H "Referer: https://www.kleinanzeigen.de/" \
  "https://www.kleinanzeigen.de/s-anzeige/[slug]/[id]-216-8032" \
  > inserat.html

# Daten extrahieren
python3 scripts/extract.py inserat.html

# Als JSON
python3 scripts/extract.py inserat.html --json

# Nur Bild-URLs
python3 scripts/extract.py inserat.html --images

# Zwei Inserate vergleichen
python3 scripts/compare.py inserat1.html inserat2.html
```

Keine externen Abhängigkeiten — nur Python-Stdlib, ab Version 3.8.

---

## Beispielausgabe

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
  • 380.001 km — hoher Kilometerstand
  • TÜV wahrscheinlich abgelaufen

Gesamtbewertung: ★☆☆☆☆
```

Und bei der Händlererkennung:

```
Verkäufertyp: ⚠️ Gewerblich (Händler)
Verkäufertyp: ✅ Privat ⚠️ (mögl. Händler — kommerzielle Sprache erkannt)
```

---

## Unterstützte Kategorien

| Kategorie | Erkannt durch | Was geprüft wird |
|---|---|---|
| Fahrzeuge | `km`, `fuel`, `power`, `marke` | Schaden, TÜV, km, Motorcode |
| Elektronik | Markenbegriffe im Titel | Zustand, Defekt, Betrugsmerkmale |
| Immobilien | `zimmer`, `wohnflaeche` | m²/Zimmer-Verhältnis, Energieausweis |
| Möbel | Schlüsselwörter | Preis vs. Neupreis |
| Allgemein | Fallback | Strukturierte Basisausgabe |

---

## Einschränkungen

- Nur `kleinanzeigen.de`-Web-URLs — App-Links zuerst umwandeln
- `ezdate`/`tuevdate` übernehmen das aktuelle Datum, wenn der Verkäufer die Felder leer lässt
- Nicht für Massenabfragen — ausschliesslich für einzelne Inserate gedacht
- Python 3.8+

---

## Mithelfen

PRs willkommen für weitere Motorcode-Mappings, erweiterte `ad_attributes`-Dokumentation, Elektronik-Betrugsmuster, Preisvergleich per Median und n8n-Workflow-Integration.

---

## Lizenz

MIT
