# Kleinanzeigen Mobile API (CAPI) — Reverse-Engineering Reference

> Source: static analysis of the official **Kleinanzeigen Android app v2026.31.2**
> (`com.ebay.kleinanzeigen`, versionCode `2026310204`, the current Google-Play build).
> This documents the app's private "CAPI" (Classifieds API) so the reader can extract
> **cleaner, richer data** than HTML scraping alone — and knows exactly which data is
> public vs. account-private.
>
> **This file is reference knowledge, not an active code path.** The shipping tool still
> reads the public **web** page (`scraper.py`, no credentials). See *Scope & Ethics* below.

---

## 1. Hosts

| Host | Purpose |
|---|---|
| `https://api.kleinanzeigen.de/api/` | Main CAPI (ads, users, counters, flags) |
| `https://gateway.kleinanzeigen.de/` | BFF microservice gateway (subscription, policy, loyalty, inventory-tree, ad-search) |
| `https://api.sandbox.kleinanzeigen.de/` | Staging (same shape, test data) |
| `https://img.kleinanzeigen.de/api/v1/prod-ads/images/…` | Image CDN (see §5) |
| `https://www.kleinanzeigen.de/` | Public web + XHR endpoints (e.g. view counter, §4) |

Base pattern for CAPI: `https://api.kleinanzeigen.de/api/<path>`.

## 2. Authentication scheme

The CAPI uses **two** independent layers (classic eBay-Classifieds "ECG" scheme):

| Layer | Header | Needed for | Notes |
|---|---|---|---|
| App identity | `Authorization: Basic <app-cred>` | **every** call | Embedded in the app binary. **Not reproduced here** — baking an app secret into a public repo just gets it rotated/banned and distributes someone else's key. |
| User identity | `X-ECG-Authorization-User: Bearer <userToken>` | user-scoped calls only | Obtained by logging in with **your own** account. Only ever your own token. |
| Context | `X-ECG-USER-AGENT`, `X-ECG-USER-VERSION`, `X-ECG-IN` | all | App version / locale metadata. |

Consequence that matters:

- **Public-read** endpoints (§3a) need only the *app* layer → they return the same data to everyone.
- **User-scoped** endpoints (§3b) need *your* Bearer token → they only ever expose **your own** account. There is no public path to another user's private ads (see *Scope & Ethics*).

The scraper's note — `api/ads/<id>.json → 401` — is exactly the missing app `Authorization: Basic` header, not a rate-limit or a captcha.

## 3. Endpoint map

### 3a. Public-read (app-auth only) — the useful ones

| Method · Path | Returns |
|---|---|
| `GET api/ads/{adId}.json` | **Full ad object** — the JSON version of the VIP page (all fields in §6) |
| `GET api/ads/similar/{adId}.json` | Algorithmic "similar ads" |
| `GET api/ads/seller-other-ads/{adId}.json` | **Other active ads of the same seller** — works for *private* sellers too, not just `/pro` stores |
| `GET api/ads.json?...` | Search / SRP (query, category, location, radius, price range, sort) |
| `GET api/ads/hp-gallery.json` | Homepage gallery |
| `GET api/ads/metadata/{categoryId}.json` · `search-metadata/{categoryId}.json` | Attribute schema per category (drives dynamic filters) |
| `GET api/users/public/{userId}/profile.json` | Public seller profile (name, since, ratings, badges) |
| `GET api/v2/counters/ads/vip/{adId}` | **View count** of an ad |
| `GET api/v2/counters/ads/watchlist` | **Watch/favourite counts** (demand signal) |
| `GET api/v2/flags/ads/{adId}` · `flags/ads/reasons` | Report flags / reasons |
| `GET api/categories.json` · `api/locations.json` · `api/locations/{locationId}.json` | Reference trees |
| `GET commercial-policy-service/v1/public/profile/{userId}` · `/v1/imprint` | Commercial seller imprint (Impressum) |
| `GET loyalty-service/public/top-traders/{userId}/super-badge` | "Top trader" badge |
| `GET manufacturer-service/v1/manufacturers` | Vehicle manufacturer catalogue |

### 3b. User-scoped (your own Bearer token) — **your account only**

| Path | Purpose |
|---|---|
| `api/users/{userId}/ads.json` | All your ads |
| `api/users/{userId}/ads/active/{adId}.json` · `ads/paused/{adId}.json` | Your **active** vs **paused/deactivated** ads |
| `api/users/{userId}/ad-drafts` · `ad-drafts/{draftId}` · `/complete` | Your unpublished drafts |
| `api/users/{userId}/duplicate-ad/{adId}.json` | Clone one of your ads |
| `api/users/{userId}/ads/extend/{adId}` · `ads/{adId}/features` | Renew / add paid features to your ad |
| `api/users/{userId}/watchlist.json` · `savedsearches` · `following` · `feed` · `conversations` | Your lists, searches, follows, inbox |
| `api/users/{userId}/account/changepassword` · `changecontactname` · `address-book` · `payment` | Account management |
| `api/users/{userId}/settings/*` · `fcmToken/{fcmToken}` | Prefs / push token |

> The write verbs (create / edit / extend / delete) on `api/users/{userId}/ads/{adId}` are bound
> to `{userId}` == the token owner. They let you automate **your own** listings — nothing else.

### 3c. Gateway microservices (BFF, mostly pro/commercial)

`biz-subscription-service/*`, `advertising-user-subscription-service/*`, `commercial-policy-service/v1/*`,
`proseller-draft-service/*`, `advertising-feedback-service/*`, `loyalty-service/*`,
`inventory-tree-service/`, `bing-ad-search/`, `liberty/delivery|reporting/`. Pro-seller / billing / ad-delivery plumbing — rarely useful for reading listings.

## 4. View / watch counters (no login)

Two ways to read an ad's popularity:

- **Web XHR** (what `signals.view_counter` uses): `GET https://www.kleinanzeigen.de/s-vac-inc-get.json?adId={adId}` with `X-Requested-With: XMLHttpRequest` → `{"numVisits": N}`.
- **CAPI**: `GET api/v2/counters/ads/vip/{adId}` (needs app-auth) and `api/v2/counters/ads/watchlist`.

Signal: **high views + long standing time (old `creationDate`) = overpriced / stale** → negotiation leverage.

## 5. Image CDN rules (empirically tested 2026-08-01)

Base: `https://img.kleinanzeigen.de/api/v1/prod-ads/images/{2hex}/{uuid}?rule={RULE}`

| Rule | Resolution | Notes |
|---|---|---|
| `$_57` | **1600 × 1096** | **Maximum.** Use this. (The app itself only references `$_2`.) |
| `$_45` | 1200 × 822 | Fallback |
| `$_59` | 960 × 658 | Older default |
| `$_2` | original / full | Used inside the app |
| `$_99` | → 404 | — |
| *(no rule)* | → 400 | rule param is required |

Suffix controls format: **`.JPG`** forces JPEG (readable everywhere), **`.AUTO`** serves AVIF (smaller, needs an AVIF-capable viewer). Reader default: `$_57.JPG`.

> ⚠️ Prior repo bug: `images.py` labelled `$_57.AUTO` as "~200px thumbnail". `$_57` is the **largest** rule, not the smallest. Fixed.

## 6. Ad object — fields beyond the web UI

The `api/ads/{adId}.json` object (and the web page's embedded JSON) carry fields the rendered
listing hides. Confirmed field names in the app model:

| Field | Meaning | Web-UI visible? |
|---|---|---|
| `latitude` / `longitude` | **Exact** ad coordinates | No — UI shows only an approximate radius circle |
| `full-address` | Street-level address (commercial ads) | Sometimes |
| `creationDate` / `activationDate` / `startDateTime` | Precise post / (re)activation timestamps | Only "vor X Tagen" |
| `userSince` (`user-since`) | Seller member-since date | Partly |
| `posterType` | `PRIVATE` / `COMMERCIAL` | As a badge |
| `contactName` / `phoneNumber` | Seller contact | Phone often hidden behind a tap |
| `storeId` | Pro-store id (→ `api/stores/{storeId}`) | As a store link |
| `priceType` | `FIXED` / `NEGOTIABLE` / `GIVE_AWAY` / `ON_REQUEST` | As "VB"/"zu verschenken" |
| `originalPrice` / `originalPriceInCents` / `PriceReduction` / `PriceChanged` | **Pre-reduction price** on discounted ads | Rarely |
| `imprint` | Commercial legal imprint | On a sub-page |
| `status` | `ACTIVE` · `PAUSED` · `RESERVED` · `EXPIRED` · `DELETED` · `BLOCKED` | Only ACTIVE ones are shown |
| `RESERVED_BUYER_MESSAGE` / `RESERVED_SELLER_MESSAGE` | Reservation banners | As a badge |
| `features` | Active paid features (Top-Ad, Highlight, bump) | As styling |
| `adSourceId` | Which surface created it | No |

## 7. The "hidden / removed listings" questions — what's actually possible

Mapped to legitimate mechanisms (all read-only, all your-own-account or public):

| Goal | Legit mechanism | Where |
|---|---|---|
| **Reserved ads** | Already public — read `status` / `RESERVED_*` fields and the "Reserviert" badge | `extractor` + `signals.detect_status()` |
| **Price history** | (a) native `originalPrice` = the one pre-reduction step; (b) `signals.PriceTracker` snapshots public price over time → you build the full curve yourself | `signals.PriceTracker` |
| **Views / demand** | View + watch counters | `signals.view_counter()` §4 |
| **A seller's other current ads** | `seller-other-ads` (private sellers too) or `/pro/{slug}` portfolio | `signals.seller_portfolio()` |
| **Expired / deleted ads** | Gone from the live API. Recover from **Wayback Machine** (`web.archive.org`) and search-engine cache. Your **own** expired ads: `api/users/{userId}/ads/paused` with your login | Wayback / your account |

**Out of scope (not built, and no legitimate public path exists):**
- Reading *another user's* paused / deactivated / deleted / draft ads. Those endpoints are bound to the owner's Bearer token; reaching them for someone else means guessing/abusing IDs against an access-control boundary (unauthorized access).
- Editing, extending, or deleting ads that aren't yours. The write endpoints are your-account-only by design.

Automating **your own** account (bulk edit, auto-renew, price-drop scheduling) via your own login token is fine — that's just using the API the app uses.

## 8. Authenticated mode — "bring your own session" (`kl_reader/auth.py`)

You supply **your own** session; nothing is read from your browser on disk. Grab it from
your logged-in browser: DevTools → Network → any request to `api.kleinanzeigen.de` → copy
the `Authorization: Bearer …` value (or the `Cookie` header). Pass it via `Session(bearer=…)`
or the env var `KA_BEARER` / `KA_COOKIE` / `KA_USER_ID`.

```python
from kl_reader import Session
s = Session(bearer="eyJ…")          # or KA_BEARER in the environment
s.visitors(3451042791)               # 👀 views for ANY ad — no starring needed
s.watchers(3451042791)               # ⭐ watchlist count
s.ad(3451042791)                     # full ad JSON (all §6 fields)
s.my_ad(1234567890, state="paused")  # your own deactivated ad  (needs user_id)
```

What login unlocks — exactly what the platform serves to **any** logged-in user (this is
what the official app and the *Kleinanzeigen-Enhanced* browser extension do): visitor +
watch counters for **any** ad, full ad JSON, search, and **your own** ads/drafts/paused
listings. What it still does **not** unlock: another user's paused/deleted/draft ads
(owner-scoped → 403 to your token, login or not) — §7 stands.

**How the extension does it (for reference):** it runs inside your logged-in browser
session and lets `gateway.kleinanzeigen.de/auth/{login,refresh}` mint the Bearer from your
cookie + CSRF — no partner/app credential. `tejado/ebk-client` instead uses the *official*
CAPI, which needs a partner app credential **plus** a user login. The bring-your-own-token
path above sidesteps both.

> **Astro note:** Kleinanzeigen has migrated its search-results and `/pro/` pages to the
> **Astro** framework. DOM selectors differ there and the CSRF token lives in an
> `astro-island` `props` blob. Our extractor parses embedded JSON / `/s-anzeige/…/{10-digit}`
> links, which are framework-agnostic, so it is unaffected — but any DOM-selector work must
> handle both the legacy and Astro layouts.

> *Not live-validated in this repo — the CAPI can only be exercised with a real session.
> Treat 401/403 as "refresh your token".*

---

*Reference only. Respect kleinanzeigen.de ToS and German/EU law. Do not store or repeat personal
data (names, phone numbers) from listings. Regenerate when the app's CAPI surface changes.*
