# CLAUDE.md — kleinanzeigen-reader

> This file is auto-read by Claude Code at session start.
> It tells Claude what this repo is, how to use it, and what to load.

## What this repo is

`kleinanzeigen-reader` is a Claude skill + Python toolkit for extracting structured
data from kleinanzeigen.de listings. It works on any category: vehicles, electronics,
real estate, furniture.

**Maintained by:** github.com/its-me-prash  
**Part of:** Balan's Group Brain OS skill ecosystem  
**Repo:** https://github.com/its-me-prash/kleinanzeigen-reader

---

## Auto-load instructions for Claude Code

When this repo is in context, Claude should:

1. **Always read `SKILL.md` first** before responding to any Kleinanzeigen-related request
2. **Use `scripts/extract.py`** for single listings — do not rewrite extraction logic inline
3. **Use `scripts/compare.py`** for 2+ listings
4. **Load the relevant category reference** from `references/categories/` based on listing type
5. **Never hardcode credentials** — fetch URLs with the curl command in SKILL.md

## Quick command reference

```bash
# Fetch a listing
curl -s -L \
  -H "User-Agent: Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15" \
  -H "Referer: https://www.kleinanzeigen.de/" \
  "[URL]" > /tmp/listing.html

# Extract
python3 scripts/extract.py /tmp/listing.html

# Compare
python3 scripts/compare.py /tmp/l1.html /tmp/l2.html
```

## Key data sources inside Kleinanzeigen HTML

| Source | Where | What it contains |
|---|---|---|
| JSON-LD | `<script type="application/ld+json">` | Title, price, images |
| `ad_attributes` | GTM JS block | All vehicle/item attributes |
| `li` field | GTM JS block | `0`=private, `1`=dealer |
| DFP block | GTM JS block | Clean price, km, EZ values |
| Hidden JSON | page JSON | Exact lat/long, `userSince`, `originalPrice`, `status` |

**Mobile API (RE):** `references/mobile-api.md` maps the app's CAPI (endpoints, auth
scheme, hidden fields). Reference only — the shipping code reads the public web page.
**Signals:** `kl_reader/signals.py` = view counter, seller portfolio, status
(reserved/sold), native price reduction, and a local `PriceTracker`.
**Authenticated mode:** `kl_reader/auth.py` `Session` (bring-your-own-token) = 👀 views +
⭐ watchers for any ad, full ad JSON, your own paused ads. Never reads browser creds from
disk; token via arg or `KA_BEARER`. Not live-validated — treat 401/403 as "refresh token".

## Critical flags to always check

- `schaden:t` → damage declared (often invisible in mobile UI)
- `tuevdate` == `ezdate` → seller left TÜV field empty → assume expired
- `li:1` → commercial dealer → different legal context (§475 BGB warranty)
- KM > 300k → note explicitly
- Duplicate: same `color`, `gearbox`, `fuel`, `power`, `emission`, `interior` + KM diff < 1000 → same car

## Session startup checklist (Claude Code)

When starting a new session with this repo cloned:

```bash
# Pull latest
git pull origin main

# Verify scripts work
python3 scripts/extract.py --help 2>/dev/null || echo "Ready"
```

---

*Auto-generated context file. Do not edit manually — regenerate via Brain OS.*
