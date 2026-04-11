# kleinanzeigen-reader

Un skill Claude qui lit les annonces kleinanzeigen.de — voitures, électronique, meubles, immobilier — et extrait les informations qui comptent vraiment.

Pas de Playwright. Pas de clé API. Pas de navigateur headless. Juste `curl` et un peu de regex qui sait où Kleinanzeigen cache ses données.

---

## Ce que ça fait

Collez une URL `kleinanzeigen.de` dans Claude et vous obtenez :

- Prix, localisation et tous les champs spécifiques à la catégorie (km, date contrôle technique, état, nombre de pièces, etc.)
- Si le vendeur est un particulier ou un professionnel — avec détection des marchands qui se font passer pour des particuliers
- Signaux d'alerte : dommages déclarés, contrôle technique expiré, kilométrage suspect, annonces de pièces détachées
- Images récupérées directement depuis le CDN Kleinanzeigen
- Comparaison côte à côte pour plusieurs annonces
- Détection de doublons — même article posté deux fois à des prix différents, une technique classique

---

## Comment ça marche

Kleinanzeigen intègre toutes ses données structurées à trois endroits qui ne changent pas, peu importe les refontes du frontend.

**Schema.org JSON-LD** — obligatoire pour le référencement Google, donc toujours présent. Titre, prix, image principale.

**`ad_attributes` dans le script GTM** — tous les attributs d'une annonce sont envoyés à Google Tag Manager sous forme de chaîne séparée par des pipes :

```
km:95000|aussenfarbe:schwarz|schaden:t|power:163|tuevdate:2026-08|shift:manuell
```

Le flag `schaden:t` (dommages déclarés) se trouve ici. Invisible sur mobile — vous ne le sauriez jamais sans regarder le HTML brut.

**Le champ `li`** — `"li":"0"` = vendeur particulier, `"li":"1"` = vendeur professionnel. Combiné avec le texte du badge dans le HTML, cela donne une détection fiable des marchands.

---

## Installer comme skill Claude

```bash
cp -r kleinanzeigen-reader/ ~/.claude/skills/
```

Ou via l'interface skills de Claude.ai.

---

## Utilisation autonome (sans Claude)

```bash
# Télécharger une annonce
curl -s -L \
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15" \
  -H "Referer: https://www.kleinanzeigen.de/" \
  "https://www.kleinanzeigen.de/s-anzeige/[slug]/[id]-216-8032" \
  > annonce.html

# Extraire les données
python3 scripts/extract.py annonce.html

# Sortie JSON
python3 scripts/extract.py annonce.html --json

# URLs des images uniquement
python3 scripts/extract.py annonce.html --images

# Comparer deux annonces
python3 scripts/compare.py annonce1.html annonce2.html
```

Aucune dépendance externe — stdlib Python uniquement, version 3.8+.

---

## Exemple de sortie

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

Signaux d'alerte :
  • Dommages déclarés (schaden:t)
  • 380.001 km — kilométrage élevé
  • Contrôle technique probablement expiré

Évaluation globale : ★☆☆☆☆
```

---

## Catégories supportées

| Catégorie | Détectée par | Ce qui est vérifié |
|---|---|---|
| Véhicules | `km`, `fuel`, `power`, `marke` | Dommages, CT, km, code moteur |
| Électronique | Mots-clés de marque dans le titre | État, défaut, signaux de fraude |
| Immobilier | `zimmer`, `wohnflaeche` | Ratio m²/pièce, certificat énergétique |
| Meubles | Correspondance de mots-clés | Prix vs. neuf |
| Général | Par défaut | Sortie structurée de base |

---

## Limitations

- URLs web `kleinanzeigen.de` uniquement — convertir les liens de l'app d'abord
- `ezdate`/`tuevdate` prennent le mois en cours si le vendeur laisse les champs vides
- Pas pour le scraping massif — uniquement pour des annonces individuelles
- Python 3.8+

---

## Contribuer

Les PRs sont les bienvenus pour plus de mappings de codes moteur, une documentation étendue des champs `ad_attributes`, des patterns de fraude électronique, la comparaison de prix par médiane, et l'intégration de nœuds de workflow n8n.

---

## Licence

MIT
