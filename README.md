# DermaAdaptive — Context-Aware Adaptive Personalized Skincare Recommendation System

> **B.Tech IT Final Year Project**  
> **Core Algorithm: REL-CAS (Reliability-Gated Context-Aware Longitudinal Adaptive Skincare)**

---

## 1. Executive Summary

DermaAdaptive is a full-stack web application that combines a **deterministic 6-stage skincare scoring pipeline**, **classical OpenCV facial image quality and proxy-feature analysis**, **real-time Open-Meteo weather context**, and a **reliability-gated adaptive scoring engine (REL-CAS)**. Instead of reacting erratically to a single noisy reading or ignoring user allergies, the system gates dynamic score updates using a multi-modal reliability score $R \in [0, 1]$ and enforces strict ingredient-restriction and breakout safety checks.

### Key Implemented Capabilities
- **6-Stage Candidate Scoring Pipeline** (`app/recommendation.py` and `app/adaptive_engine.py`):
  - **Stage 1 — Hard Safety Filtering**: Excludes products containing user-restricted ingredients **and** products with user-reported breakouts (`caused_breakout=True`) across standard generation (`POST /api/recommendations/generate`), adaptive generation (`POST /api/recommendations/adaptive`), `RETAIN_PREVIOUS`, and `GET /api/recommendations/latest` (each scoped strictly to the authenticated user).
  - **Stage 2 — Skin Type Compatibility**: `+30` points for exact skin-type match, `+20` points for universal (`all`) suitability (plus `+5` fallback in the standard recommender when neither matches).
  - **Stage 3 — Concern Targeting**: `+15` points per matched concern, capped at `30` points.
  - **Stage 4 — Comedogenic & Irritancy Safety**: `+10` points when max comedogenic rating `<= 1`, `-15` points when max comedogenic rating `>= 4` (for oily skin or acne concern in the standard recommender; whenever `>= 4` in the adaptive recommender), and `+10` points for low irritancy (`<= 1`, conditioned on `HIGH` sensitivity in the standard recommender).
  - **Stage 5 — INR Budget Matching**: `+10` points when a product's INR price matches the user's budget tier (`LOW`: `<= ₹600`, `MEDIUM`: `<= ₹1,200`, `HIGH`: all prices / flexible).
  - **Stage 6 — Reliability-Gated Longitudinal Adaptation**: Applies bounded dynamic adjustments based on reliability score $R$ and consistency factor $\Phi_c$.
  - **AM/PM Slot Selection (`_slot_suitability_score()` + `avoid_product_ids`)**: Builds distinct Morning (daytime/lightweight/SPF; avoids PM-only and exfoliants) and Evening (night/repair/exfoliating; avoids AM/SPF) routines whenever safe alternatives exist in a category, keeping Sunscreens strictly in AM. Routine cards in `static/recommendations.html` display an AM/PM selection note (`Why AM:` / `Why PM:`) derived client-side from returned product fields (`name`, `description`, `usage_instructions`, `category_name`) rather than an explicit backend slot-reason field, and display `usage_instructions` (`How to use:`) when present—falling back safely to `"No explicit AM/PM slot metadata returned by the API."` and `"Not provided in catalog."` (all 20 seeded products currently have `usage_instructions=None`).
- **Classical Computer Vision Pipeline** (`app/ai.py`, OpenCV 4): Haar Cascade frontal face detection (`minSize=(60, 60)`, loaded safely from Unicode paths via `cv2.FileStorage(..., cv2.FILE_STORAGE_MEMORY)`), Laplacian blur check (`blur_score >= 40.0`), mean grayscale brightness check (`35.0 <= brightness_score <= 225.0`), and proxy feature extraction for `oiliness` (HSV V-channel highlights), `redness` (LAB a-channel), `texture` (Canny edge ratio), and `hydration` (grayscale luminance std-dev heuristic). `get_image_quality_label()` maps the `0–100` score using the project's existing `50.0` (`MEDIUM`) and `75.0` (`HIGH`) thresholds (unchanged), returning `image_quality_label` (`LOW` / `MEDIUM` / `HIGH`) on `FaceAnalysisResult`; `static/dashboard.html` (`getImageQualityMeta()`) displays the matching badge (`#res-quality-label`) on facial-analysis results and in the Analysis History timeline. After a successful scan on `static/dashboard.html`, a **“View Recommended Products”** button (`#btn-view-recommendations`) appears and links directly to `/recommendations.html` (no new backend endpoint or auto-run); it stays hidden/reset on initial load, photo change, analysis start, failed analysis, error, or failed quality check.
- **Environmental Context Integration** (`app/environment.py`, `app/api.py`, `static/dashboard.html`): Fetches real-time temperature, relative humidity, UV index, and US AQI via the Open-Meteo public API (`GET /api/environment/current` for configured city/default); missing or invalid values yield $E_e = 0.00$ rather than fabricated data and render as `"Unavailable"` in the Dashboard UI. An optional **Use My Location** button (`#btn-env-use-location`) requests browser geolocation (`enableHighAccuracy: false`) only on explicit user click, discloses (`#env-privacy-note`) that approximate coordinates (rounded to 2 decimal places, ~1 km) are sent to Open-Meteo without storing or logging precise GPS coordinates, posts to `POST /api/environment/by-location` (`record_environment_for_approximate_location()`), and falls back to the existing `GET /api/environment/current` flow if permission is denied or unavailable.
- **Quantitative Contradiction Diagnostics UI** (`static/recommendations.html`): Displays `Cscore`, `Φc`, and three contradiction states (`No Contradiction`, `Partial Contradiction`, `Strong Contradiction`) plus an `Unavailable` fallback for missing/invalid fields, without relying solely on the Boolean `isContradictory` flag.
- **Idempotent Database Seeding & Catalog Inspection** (`app/seed.py`, `static/products.html`): Seeds 5 categories, 18 ingredients, 20 INR-priced products (`₹345` to `₹1,100` — 8 Cleansers, 5 Serums, 4 Moisturizers, 3 Sunscreens, and 0 Toners), 51 product-ingredient links, and one demo account (`demo@derma.com`) without duplicating rows on repeat runs. Routine step `Catalog ->` links open a focused single-product match view with score. The product detail modal reads the nested `GET /api/products/{id}` (`product` + `ingredients`) response and uses a flex-column layout (`max-height: min(90vh, 760px)` / `min(90dvh, 760px)`, `overflow: hidden`, `z-index: 1200`, zero `backdrop-filter`) with pinned header/footer (`flex-shrink: 0`), a scrollable body (`.product-modal-body`, `min-height: 0`, `overflow-y: auto`, `overscroll-behavior: contain`) with dark-theme scrollbars (Firefox `scrollbar-width`/`scrollbar-color` and WebKit `::-webkit-scrollbar*`), mobile (`max-width: 560px`) and short-viewport (`max-height: 620px`) responsive rules, dialog ARIA semantics (`role="dialog"`, `aria-modal="true"`, `aria-labelledby="modalTitle"`, `aria-hidden` toggling, close-button `aria-label`, `tabindex="0"` body), `Escape` and backdrop-click close, body scroll lock, scroll-to-top reset, `Tab`/`Shift+Tab` focus trapping, focus-to-close-button on open, focus restoration on close, and `:focus-visible` outlines.

---

## 2. System Architecture

```text
+-----------------------------------------------------------------------------------+
|                        DermaAdaptive Web Application UI                           |
|            (Vanilla ES6, CSS3, Dark Glassmorphism, Served from /)                 |
|  Landing | Dashboard | Adaptive Routines | Catalog | Safety Blacklist | Profile   |
+-----------------------------------------+-----------------------------------------+
                                          | JSON REST (Bearer JWT or HttpOnly Cookie)
                                          v
+-----------------------------------------------------------------------------------+
|                         FastAPI Backend Application Core                          |
|                                   (Port: 8000)                                    |
+-----------------------------------------+-----------------------------------------+
|                                         |                                         |
|  [Auth & Account Subsystem]             |  [REL-CAS Evidence Fusion Engine]       |
|  - bcrypt password hashing              |  - E_c (0.30): Current CV / profile     |
|  - HS256 JWT (7-day expiry)             |  - E_h (0.25): Longitudinal depth       |
|  - derma_session HttpOnly cookie        |  - E_e (0.15): Real weather & UV        |
|  - Email OTP & Google OAuth / ID token  |  - E_u (0.15): Usage adherence logs     |
|  - Protected CV & recommendation routes |  - E_f (0.15): User feedback reports    |
|                                         |  - Phi_c in [0.70, 1.00]: Consistency   |
|  [CV & Recommendation Pipeline]         |                                         |
|  - OpenCV 4 Haar Cascade + proxy scores |  ==> Reliability Score R in [0, 1]      |
|  - Standard 5-stage + base scoring      |  ==> Adaptation Gate A(R) in {0,0.2,    |
|  - Safety re-checks on RETAIN_PREVIOUS  |      0.5, 1.0}                          |
|    and GET /api/recommendations/latest  |  ==> S_final = S_base + A(R) * Delta    |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          | SQLAlchemy ORM (19 models)
                                          v
+-----------------------------------------------------------------------------------+
|                       Relational Knowledge Base & Storage                         |
|                 SQLite (default local) / MySQL (production config)                |
|      20 Products (₹345-₹1,100) | 18 Ingredients | 5 Categories | 51 Links         |
|  Users | Profiles | Analyses | Restrictions | Progress | Feedbacks | EmailOTPs    |
+-----------------------------------------------------------------------------------+
```

---

## 3. REL-CAS Formulation & Current Implementation Rules

### 3.1 Multi-Modal Reliability Score ($R$)
Implemented in `app/adaptive_engine.py`:

$$\mathcal{R} = \left( 0.30 \cdot E_c + 0.25 \cdot E_h + 0.15 \cdot E_e + 0.15 \cdot E_u + 0.15 \cdot E_f \right) \times \Phi_c$$

- $E_c \in [0, 1]$ (`0.30`): Current analysis quality and feature confidence (`0.35` when only self-reported profile exists).
- $E_h \in [0, 1]$ (`0.25`): Longitudinal analysis count (`0` analyses: `0.00`; `1`: `0.35`; `2`: `0.70`; `>= 3`: `1.00`).
- $E_e \in [0, 1]$ (`0.15`): Real, physically valid environment context (`0.00` missing/invalid; `0.70` temp+humidity; `0.85` adding UV or AQI; `1.00` adding both UV and AQI).
- $E_u \in [0, 1]$ (`0.15`): Recent 30-day usage-log count (`0`: `0.00`; `1–2`: `0.25`; `3–6`: `0.50`; `7–13`: `0.75`; `>= 14`: `1.00`).
- $E_f \in [0, 1]$ (`0.15`): User feedback count (`0`: `0.00`; `1–2`: `0.50`; `3–4`: `0.75`; `>= 5`: `1.00`).

### 3.2 Quantitative Contradiction Score ($C_{\text{score}}$) & Consistency Factor ($\Phi_c$)
When at least 2 analyses and 1 feedback record exist, the latest 3 feedback entries are compared against the most recent `ProgressRecord`:
- **Case A (objective improvement vs. breakout)**: If `overall_progress_status == "improved"` and any of the latest 3 feedback records has `caused_breakout=True`, $C_{\text{score}} = \text{round}(\min(1.0, \text{breakout\_count} / \text{len}(\text{latest\_feedbacks})), 4)$ and `is_contradictory = True`.
- **Case B (objective decline vs. high satisfaction)**: If `overall_progress_status == "needs_adjustment"` and mean rating `avg_rating > 3.0`, $C_{\text{score}} = \text{round}(\min(1.0, \max(0.0, (\text{avg\_rating} - 3.0) / (4.8 - 3.0))), 4)$. The Boolean `is_contradictory` flag flips `True` when `avg_rating >= 4.8` or `contradiction_score >= 0.8`.

The consistency factor scales smoothly in `[0.70, 1.00]`:

$$\Phi_c = 1.00 - 0.30 \cdot C_{\text{score}}$$

(A legacy Boolean `True` maps to `C_score = 1.0`, giving `Phi_c = 0.70`.)

### 3.3 Four Reliability Thresholds & Adaptation Levels
| Reliability Score $R$ | Reliability Level | Adaptation Level | Factor $A(R)$ | Behavior |
| :--- | :--- | :--- | :---: | :--- |
| $R \ge 0.75$ | `HIGH` | `STRONG_ADAPTATION` | `1.00` | Full dynamic score adjustment permitted |
| $0.50 \le R < 0.75$ | `MEDIUM` | `MODERATE_ADAPTATION` | `0.50` | Half-weighted dynamic adjustment |
| $0.30 \le R < 0.50$ | `LOW` | `CONSERVATIVE_ADAPTATION` | `0.20` | Conservative adaptation (20% weight) |
| $R < 0.30$ | `INSUFFICIENT` | `RETAIN_PREVIOUS` (prior exists) / `INSUFFICIENT_EVIDENCE` (no prior) | `0.00` | Retains previous recommendation (re-filtered for current safety exclusions) or returns gentle baseline essentials |

Dynamic adaptive score formula (clamped to `[5.0, 100.0]` for safe candidates; `0.00` and `EXCLUDED` for restricted/breakout products):

$$\text{Score}_{\text{final}}(p) = \text{clamp}\left(\text{Score}_{\text{base}}(p) + A(\mathcal{R}) \cdot \Delta(p),\; 5.0,\; 100.0\right)$$

Standard recommendation scores (`app/recommendation.py`) are clamped to `[10.0, 100.0]`.

### 3.4 Shared INR Budget Tiers & Seeded Price Range
Defined once in `app/recommendation.py` (`matches_budget()`) and reused by `app/adaptive_engine.py`:
- **`LOW`**: `price <= ₹600` (`BUDGET_LOW_MAX_INR = 600.0`)
- **`MEDIUM`**: `price <= ₹1,200` (`BUDGET_MEDIUM_MAX_INR = 1200.0`; note this includes products priced `<= ₹600`)
- **`HIGH`**: All prices / flexible (`True`, including `₹1,200+`)

The 20 seeded products in `app/seed.py` are priced in INR from **`₹345` to `₹1,100`** (8 Cleansers, 5 Serums, 4 Moisturizers, 3 Sunscreens, and 0 Toners). There is currently **no real seeded product priced above `₹1,200`**, so against the seeded catalog alone `MEDIUM` and `HIGH` award the same `+10` budget bonus to every product; `HIGH` tier boundary behavior above `₹1,200` is verified with isolated synthetic fixtures in `tests/test_budget_currency.py`, not by a live seeded product. `static/profile.html` displays the matching INR labels while keeping stored codes `LOW`, `MEDIUM`, and `HIGH`.

### 3.5 Recommendation Safety Filtering
- **Standard generation (`POST /api/recommendations/generate`)**: Uses `generate_recommendations_with_message()` (with `generate_recommendations()` retained as a wrapper) to enforce Stage 1 exclusion of **both** user-restricted ingredients **and** user-reported breakouts (`caused_breakout=True`) strictly scoped to the authenticated user. Excluded products are omitted from `allRankedProducts`, `amRoutine.steps`, `pmRoutine.steps`, and newly saved `RecommendationItem` rows without modifying stored feedback or prior history. When no breakout reports exist, behavior and messages stay unchanged. When breakout exclusion occurs or no safe products remain, a clear `ApiResponse.message` names the reasons and confirms no unsafe fallbacks were reintroduced (with empty safe lists and empty-slot descriptions when applicable).
- **Adaptive generation (`POST /api/recommendations/adaptive`)**: Excludes products matching current restricted ingredients **and** products with reported breakouts (`caused_breakout=True`).
- **Retained path (`RETAIN_PREVIOUS`)**: Re-checks the user's current ingredient restrictions and breakout reports before returning the old recommendation. Unsafe items are removed, safe items are sequentially re-ranked (`1..N`), AM/PM routines are rebuilt strictly from safe items, and if nothing safe remains, empty lists are returned with a safety-override explanation inside `explanation` and `feedbackInfluence`. No unsafe fallback products are reintroduced.
- **Latest saved recommendation (`GET /api/recommendations/latest`)**: Returns `data: null` (with a clear prompt to upload and analyze a facial photo first) when a user has no saved routine—it does **not** silently auto-generate a generic recommendation. When a saved routine exists, it re-checks the authenticated user's current ingredient restrictions and breakout reports **in memory without mutating stored database records or history**, rebuilds AM/PM routines from safe products only, and returns empty product/routine lists with a clear explanation in `ApiResponse.message` and routine descriptions when all products are excluded.
- **New-User Photo-First Gating & CV Fallback**: On `static/recommendations.html`, users with no saved facial analysis (`/api/analyses/history` empty) see **“Upload a Facial Photo First”** with the **“Upload & Analyze Photo →”** link jumping straight to `/dashboard.html#facial-skin-analysis` (where `scroll-margin-top: 90px` clears the sticky navbar, the section highlights briefly, and `#btn-choose-photo` receives focus), while the **Run Adaptive Algorithm** and **Standard Recompute** buttons stay disabled. When a manual `SkinProfile` is missing or empty, both `generate_recommendations_with_message()` and `execute_adaptive_recommendation()` fall back to the latest CV-detected skin type (excluding `"unknown"`) and concerns; an explicit `SkinProfile` still takes precedence.

---

## 4. Authentication & Security Model
- **Password storage (`app/auth.py`)**: Salted `bcrypt` hashing (`bcrypt.hashpw` / `bcrypt.checkpw`), normalizing legacy `$2a$` hashes to `$2b$`.
- **Sessions & tokens (`app/auth.py`, `app/main.py`)**: HS256 JWT with 7-day expiry (`ACCESS_TOKEN_EXPIRE_DAYS = 7`). `get_current_user()` accepts either `Authorization: Bearer <token>` or the `HttpOnly`, `SameSite=Lax` cookie `derma_session` (`Secure` controlled by `COOKIE_SECURE`). Inactive users are rejected with `403`, and missing/invalid tokens return `401`.
- **Auth flows (`app/main.py`, `app/auth_routes.py`)**:
  - Local auth: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
  - Email OTP: `GET /api/auth/config`, `POST /api/auth/otp/send`, `POST /api/auth/otp/verify`, `POST /api/auth/register/otp` (HMAC-SHA256 hashed OTPs with expiry and attempt limits)
  - Google OAuth & ID token: `GET /api/auth/google/login`, `GET /api/auth/google/callback` (HMAC-signed `derma_oauth_state` cookie), `POST /api/auth/google` (cryptographic Google ID token verification)
  - Session lifecycle & account deletion: `GET /api/auth/session`, `POST /api/auth/logout`, `DELETE /api/auth/account` (authenticated deletion requiring exact `"DELETE"`, matching account email, and current password verification for `local` accounts; deletes `EmailOTP` rows and cascades only the signed-in user's personal records while preserving shared catalogue tables, safely removes only that user's photos inside `UPLOAD_DIR` via `resolve_safe_upload_path()` after DB commit, and clears `derma_session`; Danger Zone UI in `static/profile.html` via `api.delete()` in `static/js/api.js`)
- **Derma Skin-ID Profile Card (`static/js/app.js`, `static/css/style.css`)**: The navbar trigger shows a compact avatar with verification badge and first-word name, opening a styled **Derma Skin-ID** card (member tag `DA-XXXX`, full name, email, status chips for role/provider/alerts/optional mobile, and a styled `Sign Out` button) with 3 snapshot tiles (`Skin Type`, `Budget`, `Scans`) lazily fetched once on open via `Promise.allSettled` (`/api/skin-profile`, `/api/profile`, `/api/analyses/history`). Uses zero `backdrop-filter`.
- **Saved Routines & One-Click Usage Logging (`app/api.py`, `app/schemas.py`, `static/recommendations.html`)**: Reuses the existing `Routine`, `RoutineItem`, and `UsageLog` models (no duplicate tables). Protected endpoints (`POST /api/routines`, `GET /api/routines`, `GET /api/routines/{id}`, `DELETE /api/routines/{id}`, `POST /api/routines/{id}/log-used`) let authenticated users save their current AM or PM routine, list and delete their own routines (strict `current_user.id` ownership; `403` for other users), and log all products in a routine as used for a given date and AM/PM slot in one action. Duplicate retries for the same `(user_id, routine_id, log_date, time_of_day)` are safely skipped without creating duplicate rows; empty routines are rejected with `400`; deleting a saved routine preserves `UsageLog` history (`routine_id` set to `NULL`).
- **7-Day Routine Adherence Calendar & Weekly Summary (`static/dashboard.html`)**: Reuses the existing authenticated `GET /api/usage/history` endpoint (strictly scoped to `current_user.id`, no backend changes) to display a responsive 7-day local calendar grid (7→4→2 columns, zero `backdrop-filter`) and weekly summary tiles (**Days with AM Logged**, **Days with PM Logged**, and **Total Routine-Use Days**). Defaults `#usage-date` via local `formatLocalDateKey(new Date())` instead of UTC `toISOString().split('T')[0]`, and preserves pure `YYYY-MM-DD` strings verbatim via `normalizeLogDateKey()` so UTC conversion cannot shift logs to the wrong day. Clearly handles empty history, older-logs-only outside the 7-day window, missing AM/PM slots (badged `Slot missing (N)` and counted in total routine-use days only), and fetch errors; displays an honest notice when the endpoint's `.limit(50)` cap is reached (`50` rows returned); and states explicitly that the calendar reflects recorded usage logs only—it does not verify or prove actual product application.
- **Safe Product Alternative Finder (`app/recommendation.py`, `app/schemas.py`, `app/api.py`, `static/products.html`)**: Authenticated, read-only endpoint `GET /api/products/{id}/alternatives?slot=AM|PM&limit=5` (reusing `matches_budget()`, `_slot_suitability_score()`, and Stage 2–5 scoring constants without changing existing recommendation scoring) flags the target product (`ACTIVE_SAFE`, `RESTRICTED`, `BREAKOUT_REPORTED`, `RESTRICTED_AND_BREAKOUT`, or `UNAVAILABLE`) and returns active same-category alternatives excluding the target, the authenticated user's restricted ingredients and breakout reports, over-budget INR items, and AM/PM slot conflicts (Sunscreens return empty for `PM` with an AM-only message). Each option includes factual `reasons` (no new clinical or efficacy claims), exclusion counts are reported, and when no safe option exists an empty list and clear message confirm no unsafe fallbacks were returned. Inside the `products.html` detail modal, users can filter by slot, inspect options, or explicitly swap an item in their own saved routine via `PATCH /api/routines/{routine_id}/replace-item` (strict `403` ownership and `400` safety/inactive/duplicate checks; UI calls `api.request(..., { method: 'PATCH' })`). Finding alternatives never automatically changes saved routines, active recommendations, or stored recommendation history.
- **User-Controlled Analysis Photo Deletion (`app/longitudinal.py`, `app/schemas.py`, `app/api.py`, `static/dashboard.html`)**: Authenticated users can delete only their own uploaded facial photo via `DELETE /api/analyses/{analysis_id}/photo` (`401` anonymous, `403` cross-user, `404` missing record). Path-safety helpers (`get_upload_dir()` reading `UPLOAD_DIR` or defaulting to project `uploads/`, and `resolve_safe_upload_path()`) block null bytes, sentinel values, symlinks (candidate and parents), relative traversal (`../`, `..\`), and paths outside the configured upload directory (`400`, leaving outside files and unsafe stored paths untouched). Safe deletion clears `SkinAnalysis.image_file_path` to `""` (`NOT NULL` column), handles missing files (`missing`), `"uploads/in-memory"` (`in_memory_only`), and repeat calls (`already_cleared`) cleanly, and preserves all analysis metrics, `SkinFeature` rows, `ProgressRecord` history, and `Recommendation` history. Photo statuses (`stored`, `missing`, `in_memory`, `deleted`, `unsafe`) are exposed on `/api/analyses/*` and `/api/progress` `history_points` without revealing raw filesystem paths; the Dashboard Analysis Chronology shows status badges and a confirmation-gated action (`window.confirm`) that refreshes via `loadProgress()`.
- **Side-by-Side Product Comparison (`static/products.html`)**: Lets catalogue users select and compare **2–3 products** side by side (strict 3-product limit, `+ Compare`/`✓ Selected` toggles synced across filters, removable chips, `Clear`, and a mobile-friendly horizontally scrollable table with dark-theme scrollbar; zero `backdrop-filter`, zero backend changes). Uses only catalogue API fields (`GET /api/products` and cached `GET /api/products/{id}`): **INR price**, **category**, **skin-type suitability**, **ingredients**, **comedogenic rating**, and **irritancy rating**. Displays **“Not provided”** for missing values while keeping numeric **`0`** values visible (`₹0`, `0`), does not infer ingredient effects or claim clinical superiority, and keeps existing product filtering, the product detail modal, and the Safe Alternative Finder intact.
- **Local SVG Favicon (`static/favicon.svg`)**: A compact local dark-obsidian and emerald SVG favicon with a font-free vector “D” mark and leaf accent is linked across all 8 HTML pages at `/favicon.svg` (no external assets).
- **Photo-analysis endpoint protections (`app/api.py`)**:
  - Both `POST /api/quality-check` and `POST /api/analyze-face` require `Depends(get_current_user)` and support both Bearer tokens and the `derma_session` cookie.
  - `POST /api/analyze-face` saves `SkinAnalysis` strictly under `current_user.id` (ignoring any client-supplied user ID) and runs `db.flush()` + `db.refresh(analysis)` before `record_progress()` so follow-up uploads do not roll back due to SQLite naive/aware datetime comparison.
- **Deployment hardening notes**: Set strong `JWT_SECRET`, `OTP_PEPPER`, and `COOKIE_SECURE=true` in production `.env` (never commit `.env`; `app/auth.py` has a development fallback for `JWT_SECRET` when unset). CORS in `app/main.py` currently uses `allow_origins=["*"]`, which should be restricted before public deployment.

---

## 5. Quick Start

### 5.1 Prerequisites
- Python 3.10+ (`Python 3.11.9` verified in the isolated test environment)
- `opencv-python-headless>=4.9.0,<5.0.0` (pinned in `requirements.txt` because OpenCV 5 removed `cv2.CascadeClassifier`, which `app/ai.py` requires)
- Modern web browser

### 5.2 Run Locally
```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
On startup, `app/main.py` initializes tables and runs `seed_database()` idempotently, then serves the web UI at `http://localhost:8000`.

### 5.3 Seeded Demo Account (`app/seed.py`)
| Role | Email | Password | Seeded State |
| :--- | :--- | :--- | :--- |
| `ROLE_USER` | `demo@derma.com` | `demo123` | Oily skin, `acne,excess_oil,enlarged_pores`, `MEDIUM` budget, Chennai location, one baseline `SkinAnalysis` (`quality_score=88.50`, baseline features `hydration`, `oiliness`, `redness`, and **`texture`** matching live CV; repeat seeding idempotently migrates a legacy `"pores"` row on that seeded demo baseline only), and one `EnvironmentContext` row |

`app/seed.py` seeds **only** `demo@derma.com`; it does **not** seed an admin account (`admin@skincare.com`).

---

## 6. Directory Structure

```text
├── app/
│   ├── adaptive_engine.py    # REL-CAS 5-evidence fusion, Phi_c, 4 thresholds, RETAIN_PREVIOUS safety override
│   ├── ai.py                 # OpenCV 4 Haar Cascade face detection & proxy feature extraction
│   ├── api.py                # Protected REST endpoints (profile, catalog, recs, CV, history, usage, feedback)
│   ├── auth.py               # bcrypt hashing, HS256 JWT, derma_session cookie, OTP HMAC, Google verification
│   ├── auth_routes.py        # Email OTP, Google OAuth/ID-token, session & logout routes
│   ├── db.py                 # SQLAlchemy engine, session, schema helper
│   ├── email_service.py      # SMTP OTP delivery helper
│   ├── environment.py        # Open-Meteo weather context integration
│   ├── longitudinal.py       # Feature delta & progress tracking
│   ├── main.py               # FastAPI app, startup seed, auth routes, static file mount
│   ├── models.py             # 19 SQLAlchemy ORM models (includes EmailOTP)
│   ├── recommendation.py     # Shared INR budget rule, standard scoring, latest rec safety re-filtering
│   ├── schemas.py            # Pydantic v2 request/response DTOs
│   ├── seed.py               # Idempotent seeder (5 categories, 18 ingredients, 20 INR products, 51 links, demo user)
│   └── validators.py         # Email, phone, and input validation helpers
├── static/
│   ├── css/style.css         # Stylesheet
│   ├── js/api.js             # Frontend API client
│   ├── js/app.js             # Navigation & shared UI helpers
│   ├── index.html            # Landing page
│   ├── dashboard.html        # CV studio, weather context, adherence & progress views
│   ├── recommendations.html  # Adaptive AM/PM routines & quantitative contradiction diagnostics
│   ├── products.html         # Catalog & formulation inspection modal
│   ├── restrictions.html     # Restricted-ingredient blacklist manager
│   ├── profile.html          # Skin profile & INR budget tier selector
│   ├── login.html            # Sign-in page
│   └── register.html         # Account registration page
├── evaluation/               # Synthetic/seeded benchmark scripts, CSV/JSON outputs, figures
├── tests/                    # 112 pytest test functions (123 collected cases) across 29 test files
├── .env.example              # Environment variable template
├── .gitignore                # Git exclusion rules
├── requirements.txt          # Python dependencies (OpenCV pinned <5.0.0)
├── README.md                 # Technical overview (this file)
├── PROJECT_STATUS.md         # Current implementation & verification status
└── PROJECT_EXPLAINER_FOR_ANYONE.md # Beginner-friendly viva walkthrough
```

---

## 7. Automated Test Suite (112 Test Functions across 29 Files)

The `tests/` directory contains **112 test functions** across **29 files** (expanding via `@pytest.mark.parametrize` to **123 collected test cases**):

| Test File | Functions | Coverage Category |
| :--- | :---: | :--- |
| `tests/test_adaptive_recommendation.py` | 16 | REL-CAS weights, gating levels, quantitative contradiction, edge cases, score bounds, and `RETAIN_PREVIOUS` safety overrides |
| `tests/test_auth_system.py` | 14 | Email OTP signup/validation/expiry/attempts/resend, Google OAuth & ID token checks, protected endpoint auth |
| `tests/test_phase4.py` | 10 | Analysis history, baseline/delta progress, environment storage, usage logs, feedback, recommendation history, cross-user isolation |
| `tests/test_generate_recommendation_safety.py` | 5 | `POST /api/recommendations/generate` auth, breakout exclusion without mutating history, no-breakout parity, cross-user isolation, and all-products-excluded empty safe lists |
| `tests/test_latest_recommendation_safety.py` | 5 | `GET /api/recommendations/latest` auth, restricted/breakout filtering without DB mutation, no-conflict behavior, cross-user isolation |
| `tests/test_saved_routines.py` | 5 | Saved AM/PM routine auth, save/list/delete preserving usage history, one-click logging, duplicate-log prevention, cross-user `403` isolation, empty/invalid `400` handling, UI wiring |
| `tests/test_account_deletion.py` | 4 | Account deletion auth (`401`), confirmation/email/password guards (`400`/`403`), owner-only cleanup + safe photo/traversal handling + catalogue preservation, `profile.html` Danger Zone UI wiring |
| `tests/test_budget_currency.py` | 4 | INR budget boundaries (`₹600`, `₹1,200`), standard vs. adaptive parity, `profile.html` INR labels & codes, and Derma Skin-ID profile card budget sync |
| `tests/test_catalog_and_seed.py` | 4 | Fresh + repeat idempotent seeding, demo baseline `pores` -> `texture` alignment & legacy migration, nested `GET /api/products/{id}` payload, `products.html` modal JS contract |
| `tests/test_delete_analysis_photo.py` | 4 | Owner photo deletion & idempotency, `401`/`403` ownership checks, preservation of metrics/features/progress/recommendations, missing & in-memory handling, relative/absolute traversal blocking (`400`), Dashboard confirm UI wiring |
| `tests/test_optional_location_env.py` | 4 | `POST /api/environment/by-location` coordinate rounding & zero GPS persistence, null/unavailable provider handling (no invented values), auth/bounds validation, and Dashboard privacy disclosure wiring |
| `tests/test_safe_alternatives.py` | 4 | Safe-alternative auth & cross-user isolation, restriction/breakout/budget/category/AM-PM filtering, non-mutation of saved/active routines, no-safe-alternative & Sunscreen PM-only rules, saved-routine swap enforcement, `products.html` wiring |
| `tests/test_adherence_calendar_ui.py` | 3 | 7-day adherence calendar markup/disclaimer/local date default, Node.js date-grouping/AM-PM-count/missing-slot/empty-state checks, and `GET /api/usage/history` auth & user isolation |
| `tests/test_cv_auth.py` | 3 | Anonymous/invalid/inactive rejections on CV routes, Bearer/cookie on `/api/quality-check`, strict `current_user.id` ownership on `/api/analyze-face` |
| `tests/test_image_quality_label.py` | 3 | Image-quality `50.0`/`75.0` threshold alignment, `get_image_quality_label()` boundaries (12 parametrized cases: `LOW`/`MEDIUM`/`HIGH`/non-finite), and Dashboard label wiring |
| `tests/test_new_user_flow.py` | 3 | No auto-generation on `GET /api/recommendations/latest`, CV fallback when `SkinProfile` is missing vs. explicit profile precedence, and `#facial-skin-analysis` photo-first UI gating contract |
| `tests/test_choose_photo_focus_ui.py` | 2 | `#facial-skin-analysis` anchor scroll, highlight, and `#btn-choose-photo` focus on direct load & `hashchange` |
| `tests/test_dashboard_ui.py` | 2 | Dashboard “View Recommended Products” button markup, accessibility, mobile sizing, `/recommendations.html` link, and Node.js visibility/reset state transitions |
| `tests/test_diagnostics_ui.py` | 2 | Quantitative contradiction HTML IDs/wiring and Node.js execution of `resolveContradictionDiagnostics()` across 12 cases |
| `tests/test_disabled_buttons_ui.py` | 2 | Accessible `:disabled` and `:focus-visible` styling for `#btn-analyze`, `#runAdaptiveBtn`, and `#generateRecBtn` |
| `tests/test_favicon.py` | 2 | Local font-free `static/favicon.svg` XML check, all 8 HTML pages linking to `/favicon.svg`, and `GET /favicon.svg` HTTP `200` check |
| `tests/test_product_compare_ui.py` | 2 | Side-by-side comparison markup/disclaimer/intact features and Node.js checks for select/remove, 3-product limit, numeric `0`, “Not provided” fallbacks, and panel auto-hide |
| `tests/test_product_modal_ui.py` | 2 | Product detail modal CSS/ARIA/dark scrollbar/responsive layout checks and Node.js inline script check (open, `aria-hidden`, scroll lock, scroll reset, `Escape` close, focus restore; stdin piped) |
| `tests/test_routine_cards_ui.py` | 2 | Routine card AM/PM rationale, `usage_instructions` escaping/fallback display, mobile-friendly layout, and Node.js card-rendering checks |
| `tests/test_date_picker_icon_ui.py` | 1 | Dashboard `#usage-date` dark `color-scheme: dark` and visible calendar picker indicator CSS check |
| `tests/test_mobile_navbar_ui.py` | 1 | Compact mobile navbar (`max-width: 768px`), unclipped `.profile-dropdown`, all links rendered, and sticky preservation |
| `tests/test_progress_empty_state_ui.py` | 1 | Dashboard zero-analysis `NO BASELINE YET` empty state vs. existing baseline/delta display via Node.js |
| `tests/test_sticky_navbar_ui.py` | 1 | Sticky `#navbar-container` positioning above `<body>` without `overflow: hidden` |
| `tests/test_usage_form_mobile_ui.py` | 1 | Mobile `Log Product Usage` grid/input containment preventing `390px` horizontal overflow |
| **Total** | **112** | **All 29 modules (123 collected test cases)** |

> **Verification scope:** All **123/123 collected test cases** across **112 test functions and 29 files** passed (`123 passed, 3 warnings in 66.89s (0:01:06)`) when executed in the **isolated copy only** using Python `3.11.9` and `pytest 9.2.0`. Tests were **not** executed inside the original project folder so existing databases stay untouched (`tests/conftest.py` removes `./test_skincare.db` on teardown). The 3 warnings are pre-existing Starlette `httpx` and FastAPI `@app.on_event("startup")` deprecation warnings.

---

## 8. Known Limitations

- **No real longitudinal human-data validation:** The REL-CAS algorithm has only been exercised with automated tests and synthetic/seeded evaluation scenarios, not real multi-week human user cohorts.
- **No demonstrated clinical efficacy:** DermaAdaptive is a software engineering and research prototype; it is not a medical device and has not been clinically validated to improve dermatological outcomes.
- **Classical CV proxy metrics only:** Skin scores (`oiliness`, `hydration`, `redness`, `texture`) are heuristic OpenCV features affected by lighting, camera hardware, and skin-tone variation rather than clinical measurements.
- **UI test scope & live browser verification status:** `tests/test_diagnostics_ui.py`, `tests/test_dashboard_ui.py`, `tests/test_routine_cards_ui.py`, `tests/test_product_modal_ui.py`, `tests/test_product_compare_ui.py`, `tests/test_adherence_calendar_ui.py`, and `tests/test_progress_empty_state_ui.py` check HTML/CSS/ARIA rules statically and execute extracted JS helpers/handlers in Node.js (and `tests/test_safe_alternatives.py`, `tests/test_delete_analysis_photo.py`, `tests/test_image_quality_label.py`, `tests/test_account_deletion.py`, and `tests/test_optional_location_env.py` check UI wiring statically). Earlier automated live browser checks verified the mobile usage form, zero-analysis empty state, `#usage-date` dark calendar icon, and compact mobile navbar + `#profile-dropdown`. **Automated browser verification of authenticated account deletion (`profile.html`) and optional GPS/AQI weather (`dashboard.html`) was blocked** (Chrome DevTools MCP failed to connect to `DevToolsActivePort`, returning HTTP `403`). In a **later manual check by the project owner** against the isolated server (`http://127.0.0.1:8012`, temporary DB `manual_verify_temp.db`), server logs confirmed account-deletion API checks passed (`DELETE /api/auth/account` → `403` on failed guard, `200` on synthetic account deletion, `/login.html?account_deleted=1` → `200`, post-deletion `POST /api/auth/login` → `401`) and the location endpoints returned `200` (`GET /api/environment/current`, `POST /api/environment/by-location`); specific rendered AQI/UV values and browser geolocation-prompt/denied UI states were not independently verified by automation or server logs. Live browser rendering of the product detail modal, side-by-side comparison view, safe-alternative finder UI, 7-day adherence calendar, and photo-delete controls has also not been inspected.
- **Usage-history cap & server date default:** `GET /api/usage/history` returns at most the **50** most recent records (`.limit(50)`), so more than 50 logs inside a 7-day window could be truncated (the Dashboard UI displays an explicit notice when 50 records are returned). `UsageLogRequest.log_date` defaults to the UTC date only when a client omits `logDate`; the Dashboard form always submits an explicit local calendar date.
- **Routine-card metadata gaps:** None of the 20 seeded products define `usage_instructions` yet (all render `"Not provided in catalog."`), and `RecommendationItemDto` has no explicit backend slot-reason field—so the UI derives `Why AM:` / `Why PM:` strictly from returned product fields (`name`, `description`, `usage_instructions`, `category_name`).
- **Seeded catalog coverage:** All 20 seeded products fall within `₹345–₹1,100` (no real seeded product priced above `₹1,200`, so the `HIGH` budget tier is not demonstrated by a live seeded product) and 0 products belong to the seeded `Toner` category.
- **Stale auxiliary scripts/docs outside this update:** Accepted camera-ready paper files, reviewer-response documents, and older evaluation scripts/audit notes were intentionally left unchanged by this documentation update.
