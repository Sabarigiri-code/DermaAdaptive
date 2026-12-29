# DermaAdaptive: Simple Beginner-to-Viva Guide

> *Indha guide-a padichaa, coding or skincare pathi basic knowledge mattum irundhaalum current source code-ku 100% match aagura maadhiri project-a clear-a explain panna mudiyum.*

---

## 1. What Is This Project in 60 Seconds?

Think of DermaAdaptive as a **safety-first digital skincare helper**:
1. **Checks your photo (with quality gates)**: Rejects blurry, too-dark, too-bright, or faceless images using OpenCV 4, then computes simple proxy skin scores. After a successful scan on the Dashboard, a **“View Recommended Products”** button appears and links directly to `/recommendations.html` (it stays hidden/reset otherwise and does not auto-run a recommendation).
2. **Checks real weather**: Pulls live temperature, humidity, and UV index via Open-Meteo (if unavailable, evidence stays `0.00` — no fake numbers).
3. **Checks your allergies & breakouts**: Blocks restricted ingredients **and** products you reported caused breakouts across all recommendation paths (`generate`, `adaptive`, `RETAIN_PREVIOUS`, and `latest`).
4. **Avoids erratic routine flips**: Uses a **Reliability Score ($R$)** called **REL-CAS** so noisy or contradictory signals smoothly reduce how much product scores shift.

---

## 2. How the 6-Stage Pipeline Works

Think of it like 6 checkpoints:

| Stage | What It Does | Exact Current Rule in Code |
| :--- | :--- | :--- |
| **Stage 1: Safety Filtering** | Hard exclusion of unsafe products | All recommendation paths (`POST /api/recommendations/generate`, `POST /api/recommendations/adaptive`, `RETAIN_PREVIOUS`, and `GET /api/recommendations/latest`) block both user-restricted ingredients and breakout-reported products (`caused_breakout=True`) strictly scoped to the signed-in user. |
| **Stage 2: Skin Type Match** | Matches product suitability | Exact match `+30` pts, universal (`all`) `+20` pts (plus `+5` fallback in standard scoring). |
| **Stage 3: Concern Targeting** | Matches skin concerns | `+15` pts per matched concern, capped at `30` pts. |
| **Stage 4: Comedogenic & Irritancy** | Checks pore-clogging & irritation ratings | Max comedogenic `<= 1` gets `+10`; `>= 4` gets `-15` (for oily skin/acne in standard scoring; unconditionally in adaptive scoring). Low irritancy (`<= 1`) gets `+10` (only for `HIGH` sensitivity in standard scoring). |
| **Stage 5: INR Budget Match** | Shared Rupee budget tiers (`matches_budget()`) | **`LOW`:** `<= ₹600`, **`MEDIUM`:** `<= ₹1,200` (includes `<= ₹600`), **`HIGH`:** all prices / flexible (including `> ₹1,200`). Matches add `+10` pts. Current 20 seeded products cost **`₹345` to `₹1,100`** (no Toner products and no real seeded product above `₹1,200`). |
| **Stage 6: REL-CAS Reliability Gate** | Controls how much dynamic updates move scores | Computes $R \in [0, 1]$ and applies gate weight $A(R) \in \{0.00, 0.20, 0.50, 1.00\}$. |

Score limits:
- Standard recommender: clamped to **`10.0` to `100.0`**.
- Adaptive recommender: safe products clamped to **`5.0` to `100.0`**; restricted or breakout products get **`0.00` (`EXCLUDED`)**.

---

## 3. The Core Research Formula (REL-CAS)

$$\mathcal{R} = \left( 0.30 \cdot E_c + 0.25 \cdot E_h + 0.15 \cdot E_e + 0.15 \cdot E_u + 0.15 \cdot E_f \right) \times \Phi_c$$

- $E_c$ (`0.30`): Current photo quality and feature confidence (`0.35` if only questionnaire profile exists).
- $E_h$ (`0.25`): How many skin analyses exist (`0` $\to$ `0.00`, `1` $\to$ `0.35`, `2` $\to$ `0.70`, `>= 3` $\to$ `1.00`).
- $E_e$ (`0.15`): Valid real weather context (`0.00` if missing/invalid; `0.70`–`1.00` when temp + humidity + optional UV/AQI are present).
- $E_u$ (`0.15`): Recent 30-day usage-log adherence (`0` $\to$ `0.00`, up to `>= 14` $\to$ `1.00`).
- $E_f$ (`0.15`): Feedback report count (`0` $\to$ `0.00`, up to `>= 5` $\to$ `1.00`).

### Contradiction Factor ($\Phi_c$) — Smooth, Not Just On/Off
$$\Phi_c = 1.00 - 0.30 \cdot C_{\text{score}} \quad \text{(range } [0.70,\; 1.00]\text{)}$$
- Photo says improved, but recent feedback reports a breakout (Case A): $C_{\text{score}} = \text{breakout\_count} / \text{len}(\text{latest\_feedbacks})$ (up to 3 latest feedbacks), `is_contradictory = True`.
- Photo says needs adjustment, but average rating of up to 3 latest feedbacks is `> 3.0` (Case B): $C_{\text{score}} = (\text{avg\_rating} - 3.0) / (4.8 - 3.0)$ clamped to `[0, 1]`. Flag turns `True` when `avg_rating >= 4.8` or `C_score >= 0.8`.
- On `/recommendations.html`, the diagnostics panel shows **`Cscore`**, **`Φc`**, and three states (**`No Contradiction`**, **`Partial Contradiction`**, **`Strong Contradiction`**) plus **`Unavailable`** if values are missing/invalid — so partial contradictions are not falsely shown as aligned.
- Each routine card also shows **`Why AM:` / `Why PM:`** (derived strictly from returned product fields like `name`, `description`, `usage_instructions`, and `category_name`, since the backend does not yet return a dedicated slot-reason field) and **`How to use:`** (`usage_instructions` when available). Missing values fall back honestly to `"No explicit AM/PM slot metadata returned by the API."` and `"Not provided in catalog."` (currently all 20 seeded products have no `usage_instructions`).

### The Four Thresholds & Adaptation Levels
| Score $R$ | Level | Adaptation Mode | Weight $A(R)$ | Plain Meaning |
| :--- | :--- | :--- | :---: | :--- |
| `>= 0.75` | `HIGH` | `STRONG_ADAPTATION` | `1.00` | Full dynamic score adjustment allowed |
| `0.50` to `< 0.75` | `MEDIUM` | `MODERATE_ADAPTATION` | `0.50` | Half-strength adjustment for stability |
| `0.30` to `< 0.50` | `LOW` | `CONSERVATIVE_ADAPTATION` | `0.20` | Small, cautious shift only |
| `< 0.30` | `INSUFFICIENT` | `RETAIN_PREVIOUS` (if prior exists) / `INSUFFICIENT_EVIDENCE` (if no prior) | `0.00` | Keeps old safe routine (or gentle baseline) |

**Safety override on retained & latest routines:**
- If `RETAIN_PREVIOUS` runs and the user added a new allergy or breakout report after the old routine was saved, those unsafe products are removed before returning the routine, AM/PM steps are rebuilt from safe items only, and if nothing safe remains, empty lists are returned with an explanation (never unsafe fallbacks).
- `GET /api/recommendations/latest` does the exact same safety re-check **in memory**, without editing or deleting saved DB history—and if a new user has no saved routine yet, it returns `data: null` instead of auto-generating generic suggestions.
- **Photo-first flow for new users**: On `/recommendations.html`, if the user has no facial analysis yet, the page shows **“Upload a Facial Photo First”** with an **“Upload & Analyze Photo →”** link jumping directly to `/dashboard.html#facial-skin-analysis` (focusing the **Choose Photo** button) and keeps the Run buttons disabled. Once a photo is analyzed, if no manual `SkinProfile` is saved, recommendations automatically fall back to the latest CV-detected skin type and concerns (an explicit `SkinProfile` always takes precedence).
- **Derma Skin-ID card**: The navbar profile pill opens a compact **Derma Skin-ID** card showing member tag (`DA-XXXX`), verified badge, account chips (`Member`/`Admin`, sign-in provider, alerts), `Sign Out`, and 3 lazy-loaded snapshot tiles (`Skin Type`, `Budget`, `Scans`).
- **Save & log routines in one click**: Using the existing `Routine`, `RoutineItem`, and `UsageLog` models, signed-in users can save their AM or PM routine, view and delete saved routines (deleting keeps past usage logs), and log all products in a routine as used today in one click. Every endpoint enforces user ownership (`403` for other users), rejects empty routines (`400`), and skips duplicate logs for the same user, routine, date, and AM/PM slot.
- **Local favicon**: A dark-and-emerald SVG favicon (`/favicon.svg`) is linked on all 8 pages.
- **Catalog product detail modal (`/products.html`)**: Uses a fixed header (title, brand, category, close button) and fixed footer (`Close` + `Check in Routines →`) with a scrollable inner body and a dark-theme scrollbar (Firefox and WebKit). Adapts cleanly to mobile and short windows, includes dialog ARIA labels, closes on `Escape` or backdrop click, locks background scrolling, traps `Tab`/`Shift+Tab` focus, focuses the close button on open, and restores focus on close. *(Live browser visual rendering has not been inspected yet—checked via static rules and Node.js only.)*
- **7-day Routine Adherence Calendar (`/dashboard.html`)**: Uses your existing `GET /api/usage/history` logs (only your own account) to show a 7-day AM/PM calendar and weekly summary (**Days with AM Logged**, **Days with PM Logged**, **Total Routine-Use Days**). Keeps dates in your **local timezone** (never letting UTC shift a log to yesterday/tomorrow), handles empty history and missing AM/PM slots cleanly, warns honestly if the server's **50-record history limit** is hit, and clearly explains that it reflects recorded usage logs only—it does **not** prove actual product application. *(Live browser visual rendering has not been inspected yet.)*
- **Safe Product Alternative Finder (`/products.html`)**: Inside the product detail modal, signed-in users can run the read-only finder (`GET /api/products/{id}/alternatives`) to see safe same-category alternatives filtered by their **ingredient restrictions**, **breakout reports**, **skin profile**, **INR budget**, and optional **AM/PM slot** (Sunscreens return none for `PM`). Each option lists factual reasons (no new clinical claims); if nothing safe fits, it says so clearly with zero unsafe fallbacks. Users can explicitly swap an item in their own saved routine (`PATCH /api/routines/{routine_id}/replace-item`), while active recommendations and stored recommendation history are never modified automatically. *(Live browser visual rendering has not been inspected yet.)*
- **Delete Uploaded Facial Photo (`/dashboard.html`)**: Users can delete only their own uploaded photo via `DELETE /api/analyses/{analysis_id}/photo` after confirming in the UI. Strict upload-path safety checks block traversal or symlinks outside the configured upload directory, photo statuses (`stored`, `missing`, `in_memory`, `deleted`, `unsafe`) are shown without revealing filesystem paths, and deleting a photo **keeps all analysis metrics, feature rows, progress records, and recommendation history**. *(Live browser visual rendering has not been inspected yet.)*
- **Side-by-Side Product Comparison (`/products.html`)**: Users can pick **2–3 catalogue products** to compare side by side in a mobile-friendly scrollable table using catalogue API fields only (**INR price**, **category**, **skin-type suitability**, **ingredients**, **comedogenic rating**, and **irritancy rating**). Missing values show **“Not provided”**, numeric **`0`** stays visible, no ingredient effects are inferred or clinical superiority claimed, and existing filtering, the product modal, and the Safe Alternative Finder remain intact. *(Live browser visual rendering has not been inspected yet.)*
- **Clear Image-Quality Labels (`/dashboard.html`)**: `app/ai.py` (`get_image_quality_label()`) maps the `0–100` quality score to **`LOW`**, **`MEDIUM`**, or **`HIGH`** using the project's existing `50.0` and `75.0` thresholds (unchanged), and the Dashboard displays the matching badge alongside the score on facial-analysis results and in the Analysis History timeline.
- **User Account Deletion (`/profile.html`)**: Signed-in users can permanently delete their own account from the Danger Zone card (`DELETE /api/auth/account`) after typing `DELETE`, confirming their email, verifying their current password (for `local` accounts), and accepting `window.confirm`. Only that user's personal records and safely stored uploaded photos are deleted, while shared catalogue products and other users' data remain untouched. *(Automated browser verification was blocked by Chrome DevTools connection failure; a later manual check by the project owner on the isolated server confirmed `403` guard rejection, `200` synthetic deletion, redirect to `/login.html?account_deleted=1`, and `401` on post-deletion login.)*
- **Optional Location-Based Weather & AQI (`/dashboard.html`)**: Clicking **Use My Location** discloses that approximate coordinates (rounded to ~1 km) are sent to Open-Meteo without storing or logging precise GPS coordinates, asks browser permission only on click, displays resolved location/UV/AQI (or **`Unavailable`** when missing—never invented), and falls back to the existing city/default weather flow if permission is denied or unavailable. *(Automated browser verification was blocked by Chrome DevTools connection failure; a later manual check by the project owner on the isolated server returned `200 OK` on `GET /api/environment/current` and `POST /api/environment/by-location`, though specific rendered AQI/UV values and geolocation-prompt/denied UI output were not recorded by automation or server logs.)*

---

## 4. Simple Technical Choices (Viva Answers)

### Q1: Why OpenCV 4 instead of Deep Learning / CNN?
Classical OpenCV 4 runs on CPU without large private clinical datasets or GPUs. It verifies a face with Haar Cascade (`minSize=(60, 60)`), rejects blurry images (`blur_score < 40.0`) and bad lighting (`brightness_score < 35.0` or `> 225.0`), and computes deterministic proxy features (`oiliness`, `hydration`, `redness`, `texture`). *(Note: `requirements.txt` pins `opencv-python-headless>=4.9.0,<5.0.0` because OpenCV 5 removed `cv2.CascadeClassifier`.)*

### Q2: How is login & photo-upload security handled?
- Passwords use salted **`bcrypt`** hashing.
- Sessions use **HS256 JWT** (7-day expiry) via either `Authorization: Bearer` header or the **`HttpOnly`, `SameSite=Lax` cookie `derma_session`**.
- Supports local login/register, **Email OTP** verification, and **Google OAuth / verified ID-token** login.
- Both photo endpoints (`POST /api/quality-check` and `POST /api/analyze-face`) **require a logged-in user** (Bearer token or session cookie). Saved analyses are tied strictly to `current_user.id`, ignoring any user ID sent by the client.

### Q3: How many tests do we have and what did we verify?
The `tests/` folder contains **112 test functions across 29 files (123 collected test cases)** covering REL-CAS & `RETAIN_PREVIOUS` overrides (16), auth/OTP/Google OAuth (14), Phase 4 history/progress/isolation (10), standard `generate` breakout safety & all-excluded empty lists (5), latest recommendation safety re-filtering (5), saved AM/PM routines, one-click logging, duplicate-log prevention & cross-user isolation (5), authenticated account deletion, confirmation/password guards, safe photo cleanup & catalogue preservation (4), INR budget parity, UI labels & profile-card sync (4), fresh/repeat seeding, demo `pores` → `texture` alignment & catalog modal (4), user-controlled photo deletion, ownership, path-traversal blocking & metric preservation (4), optional approximate-location weather/AQI, coordinate rounding & unavailable fallback (4), safe-alternative finder filters, no-safe-alternative behavior, saved-routine swap enforcement & UI wiring (4), 7-day adherence calendar local date grouping/AM-PM counts/empty states & usage-history isolation (3), CV endpoint auth (3), `LOW`/`MEDIUM`/`HIGH` image-quality label boundaries & Dashboard wiring (3), new-user photo-first gating, CV fallback & `#facial-skin-analysis` link (3), `#facial-skin-analysis` highlight & `#btn-choose-photo` focus (2), Dashboard post-scan “View Recommended Products” button & state transitions via Node.js (2), contradiction diagnostics UI via Node.js (2), disabled-button & `:focus-visible` styling (2), local SVG favicon & HTML link checks (2), side-by-side product comparison selection/limit/missing-value checks via Node.js (2), product detail modal layout/dark scrollbar/accessibility & Node.js keyboard/focus checks (2), routine card AM/PM rationale & `usage_instructions` display via Node.js (2), dark `#usage-date` picker icon (1), compact mobile navbar & unclipped dropdown (1), zero-analysis `NO BASELINE YET` empty state via Node.js (1), sticky `#navbar-container` (1), and mobile usage-form containment (1).  
All **123/123 collected test cases** passed (`123 passed, 3 warnings in 66.89s (0:01:06)`) **in the isolated copy only** (not inside the original project folder, so original databases stay untouched; all 3 warnings are pre-existing Starlette/FastAPI deprecation warnings).

### Q4: What are the honest limitations to mention to examiners?
1. **No real longitudinal human-data validation** yet — tested with automated tests and synthetic/seeded scenarios, not multi-week human user cohorts.
2. **No demonstrated clinical efficacy** — this is a software/research prototype, not a medical device.
3. **Proxy CV metrics only** — lighting, camera quality, and skin tone affect classical OpenCV scores.
4. **Catalogue coverage**: All 20 seeded products cost `₹345`–`₹1,100` (0 Toner products, and no real seeded product priced above `₹1,200`, so the `HIGH` tier is only verified by synthetic boundary tests rather than a live seeded product).
5. `tests/test_diagnostics_ui.py`, `tests/test_dashboard_ui.py`, `tests/test_routine_cards_ui.py`, `tests/test_product_modal_ui.py`, `tests/test_product_compare_ui.py`, `tests/test_adherence_calendar_ui.py`, and `tests/test_progress_empty_state_ui.py` check HTML/CSS/ARIA wiring and run JS helpers/handlers in Node.js (and `tests/test_safe_alternatives.py`, `tests/test_delete_analysis_photo.py`, `tests/test_image_quality_label.py`, `tests/test_account_deletion.py`, and `tests/test_optional_location_env.py` check UI wiring statically). Earlier automated live browser checks verified the mobile usage form, zero-analysis empty state, `#usage-date` dark calendar icon, and compact mobile navbar + `#profile-dropdown`. **Automated browser verification of authenticated account deletion (`profile.html`) and optional GPS/AQI weather (`dashboard.html`) was blocked** (Chrome DevTools MCP failed to connect to `DevToolsActivePort`, returning HTTP `403`). In a **later manual check by the project owner** on the isolated server (`127.0.0.1:8012`, temporary DB `manual_verify_temp.db`), server logs confirmed account-deletion API checks passed (`403` guard, `200` delete, `200` redirect, `401` post-deletion login) and the location endpoints returned `200` (`GET /api/environment/current`, `POST /api/environment/by-location`); specific rendered AQI/UV values and browser geolocation-prompt/denied UI output were not recorded by automation or server logs. Live browser visual rendering of the product detail modal, side-by-side comparison view, safe-alternative finder UI, 7-day adherence calendar, and photo-delete controls has also **not** been inspected.
6. `GET /api/usage/history` returns at most the **50** most recent usage logs (`.limit(50)`); the Dashboard notes this honestly if 50 rows are returned, and `UsageLogRequest.log_date` defaults to UTC only if a client omits `logDate`.
7. None of the 20 seeded products currently include `usage_instructions` (cards show `"Not provided in catalog."`), and AM/PM rationale is derived client-side from returned product fields rather than an explicit backend slot-reason field.

---

## 5. How to Run Locally

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Open `http://localhost:8000`.  
Seeded demo account (only account seeded by `app/seed.py`; no admin account is seeded):
- **Email:** `demo@derma.com`
- **Password:** `demo123`
- **Seeded profile:** Oily skin, `MEDIUM` INR budget, Chennai, 1 baseline analysis (`quality_score=88.50`, baseline features `hydration`, `oiliness`, `redness`, and **`texture`** matching live CV; repeat seeding idempotently migrates a legacy `"pores"` row on that seeded demo baseline only), and 1 weather context entry.
