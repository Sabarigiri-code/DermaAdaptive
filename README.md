# DermaAdaptive — Context-Aware Adaptive Personalized Skincare Recommendation System

> **B.Tech IT Final Year Project (Semester 7 Review & Production Software System)**  
> **Research Architecture: Reliability-Gated Multi-Modal Longitudinal Adaptation**

---

## 1. Executive Summary & Abstract
DermaAdaptive is an end-to-end clinical skincare intelligence platform that bridges the gap between static recommendation lists and dynamic dermatological reality. While conventional recommendation systems suffer from static bias and erratic recommendation flipping due to noisy signals, DermaAdaptive introduces a **closed-loop 6-stage algorithmic personalization engine** coupled with a **Reliability-Gated Evidence Fusion mechanism ($R$)**.

### Key System Highlights
- **Deterministic 6-Stage Candidate Vetting**: 
  - **Stage 1**: Zero-compromise Hard Safety Filtering eliminating allergen/irritant blacklists.
  - **Stage 2**: Physiological skin-type suitability matching (+30 pts exact, +20 universal).
  - **Stage 3**: Concern targeting via bio-active ingredient matching (Niacinamide, Salicylic Acid, Ceramides, Cica).
  - **Stage 4**: Comedogenic and irritancy safety weighting.
  - **Stage 5**: User economic budget constraint matching.
  - **Stage 6**: Longitudinal adaptation gated by multi-modal evidence reliability $R$.
- **Classical Computer Vision Analysis**: Laplacian blur checks ($\text{Var} \ge 100$), luminance range verification, HSV/LAB color space erythema extraction, and Canny gradient edge pore density metrics.
- **Real-Time Environmental Context Awareness**: Automated Open-Meteo API integration capturing live UV index, temperature, humidity, and weather conditions to adjust photoprotection and barrier recovery.
- **Controlled Longitudinal Tracking**: Multi-session follow-up tracking quantitative metric deltas ($\Delta \text{Hydration}, \Delta \text{Oiliness}, \Delta \text{Redness}, \Delta \text{Texture}$) without erratic routine churn.

---

## 2. System Architecture

```
+-----------------------------------------------------------------------------------+
|                        DermaAdaptive Web Application UI                           |
|             (Modern Glassmorphism UI, Vanilla ES6, Responsive CSS3)               |
|   Landing | Live Consultation | Dashboard | Adaptive Routines | Catalog | Safety  |
+-----------------------------------------+-----------------------------------------+
                                          | JSON REST / Bearer JWT
                                          v
+-----------------------------------------------------------------------------------+
|                      Unified Python FastAPI Application Core                      |
|                                (Port: 8000)                                       |
+-----------------------------------------+-----------------------------------------+
|                                         |                                         |
|  [Computer Vision Subsystem]            |  [Multi-Modal Evidence Fusion Engine]   |
|  - Laplacian Blur Variance              |  - Ec: Visual Quality & Confidence     |
|  - LAB / HSV Erythema Redness           |  - Eh: Longitudinal Trajectory Depth    |
|  - Canny Texture / Pore Density         |  - Ee: Real Weather & UV (Open-Meteo)   |
|                                         |  - Eu: Usage Adherence Log Ratio       |
|  [6-Stage Recommendation Pipeline]      |  - Ef: User Tolerability Feedback       |
|  1. Hard Safety Allergen Filter         |  - Phi_c: Signal Consistency Penalty    |
|  2. Skin Compatibility Match            |                                         |
|  3. Bio-Active Concern Match            |  ==> Reliability Score R in [0, 1]      |
|  4. Comedogenic Penalty                 |  ==> Gating Factor A(R) in [0, 1]       |
|  5. Budget & Category Ranking           |  ==> Final = S_base + A(R) * Delta      |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          | SQLAlchemy ORM
                                          v
+-----------------------------------------------------------------------------------+
|                       Relational Knowledge Base & Storage                         |
|               SQLite (Zero-Setup Default) / MySQL 8.4 Production                  |
|     20 Vetted Products | 18 Active Ingredients | 5 Relational Categories          |
|      Users | SkinProfiles | Analyses | Restrictions | Progress | Feedbacks        |
+-----------------------------------------------------------------------------------+
```

---

## 3. Mathematical & Algorithmic Formulation

### 3.1 Multi-Modal Reliability Fusion ($R$)
$$\mathcal{R} = \left( 0.30 \cdot E_c + 0.25 \cdot E_h + 0.15 \cdot E_e + 0.15 \cdot E_u + 0.15 \cdot E_f \right) \times \Phi_c$$

Where:
- $E_c \in [0, 1]$: Current visual capture quality & confidence score.
- $E_h \in [0, 1]$: Historical trajectory depth across evaluation sessions.
- $E_e \in [0, 1]$: Environmental weather reliability and recency.
- $E_u \in [0, 1]$: User daily regimen adherence compliance ratio.
- $E_f \in [0, 1]$: Qualitative user tolerability feedback and breakout check.
- $\Phi_c \in \{0.65, 1.0\}$: Cross-modal consistency penalty ($\Phi_c = 0.65$ if CV features contradict user-reported irritation).

### 3.2 Gating Policy & Score Attenuation ($A(R)$)
$$A(\mathcal{R}) = \begin{cases} 
1.00 & \text{if } \mathcal{R} \ge 0.70 \quad (\text{Strong Adaptation}) \\
0.50 & \text{if } 0.30 \le \mathcal{R} < 0.70 \quad (\text{Moderate / Conservative Adaptation}) \\
0.00 & \text{if } \mathcal{R} < 0.30 \quad (\text{Gated: Retain Previous Regimen})
\end{cases}$$

$$\text{Score}_{\text{final}} = \text{Score}_{\text{base}} + A(\mathcal{R}) \cdot \Delta_{\text{adaptive}}$$

---

## 4. Quick Start & Demonstration Guide

### 4.1 Prerequisites
- Python 3.10+ (Python 3.12 verified)
- Modern Web Browser (Chrome / Edge / Firefox)

### 4.2 Start System (Single Command)
Open PowerShell / Terminal in project directory:
```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
The server will initialize tables, auto-seed products, ingredients, and demo accounts, and begin serving at:
👉 **`http://localhost:8000`**

### 4.3 Pre-Seeded Demo Credentials
| Role | Email | Password | Pre-Configured State |
| :--- | :--- | :--- | :--- |
| **Demo User** | `demo@derma.com` | `demo123` | Oily skin, Acne/Pores concern, Chennai location, baseline CV analysis |
| **Admin** | `admin@skincare.com` | `admin123` | Administrator privileges |

---

## 5. Walkthrough for Viva / Project Review Demonstration

Follow this exact sequence to explain the project with maximum confidence to the external examiner:

### Step 1: Landing Page & Live Interactive Consultation (`/index.html`)
- Open `http://localhost:8000`.
- Show the **Hero Section** highlighting the 6-stage clinical architecture.
- Demonstrate the **Instant Facial Routine Matcher preview**:
  - Switch Skin Type from *Oily* to *Dry/Sensitive*.
  - Show how the recommended 4-step regimen automatically recalculates from salicylic-acid cleansers to ceramide hydrating cleansers!

### Step 2: Sign In & Live Workspace (`/login.html`)
- Click **Sign In** and enter `demo@derma.com` / `demo123`.
- Land on the **Personalized Skincare Dashboard** (`/dashboard.html`).
- Highlight:
  - **Live Environmental Module**: Point out real-time temperature, humidity, UV Index, and weather condition fetched via Open-Meteo.
  - **Computer Vision Studio**: Show the Laplacian blur validation score ($88.50$), confidence score, and extracted proxy feature dials (Hydration, Oiliness, Redness, Texture).

### Step 3: Stage 1 Hard-Filtering Blacklist Demo (`/restrictions.html`)
- Click **Safety Blacklist** in the navbar.
- Explain: *"Unlike soft AI heuristics, Stage 1 is a 0-tolerance hard mathematical filter."*
- Select an ingredient (e.g. `Fragrance / Parfum` or `Salicylic Acid`) and reason (*Contact Dermatitis*).
- Click **Add to Restricted Blacklist**.

### Step 4: Adaptive Routine Execution & Diagnostics (`/recommendations.html`)
- Navigate to **Adaptive Routines**.
- Click **Run Adaptive Algorithm**.
- Showcase the **Reliability Diagnostics Panel**:
  - Show the computed Reliability Score $R$.
  - Explain the **5-Dimensional Evidence Meters** ($E_c, E_h, E_e, E_u, E_f$).
  - Show the AM and PM Step-by-Step regimen with match scores, base scores, and adaptive deltas!
  - Point out that any product containing the restricted active from Step 3 has been strictly excluded!

### Step 5: Product Catalog & Ingredient Transparency (`/products.html`)
- Navigate to **Catalog**.
- Filter by category (Cleansers, Serums, Moisturizers, Sunscreens).
- Click **Inspect Formulation** on any product to reveal full INCI ingredients, comedogenic ratings, and irritancy scores.

---

## 6. Directory Structure

```
├── app/
│   ├── adaptive_engine.py    # 5-evidence reliability score R & gating policy A(R)
│   ├── ai.py                 # Classical OpenCV skin feature extraction pipeline
│   ├── api.py                # REST endpoints (Profile, Products, Recs, Context)
│   ├── auth.py               # BCrypt password hashing & JWT token issuance
│   ├── db.py                 # SQLAlchemy engine & SQLite / MySQL database session
│   ├── environment.py        # Open-Meteo real-time environmental context integration
│   ├── longitudinal.py       # Multi-session feature delta & progress tracking
│   ├── main.py               # FastAPI entrypoint, CORS, startup auto-seed & static mount
│   ├── models.py             # Relational schema (18 models: Users, Products, Ingredients)
│   ├── recommendation.py     # 6-Stage deterministic candidate scoring engine
│   ├── schemas.py            # Pydantic v2 validation DTOs
│   └── seed.py               # Auto-seeding catalog, ingredients & demo accounts
├── static/                   # Pure ES6 Frontend (Hosted directly on root /)
│   ├── css/style.css         # Modern clinical dark glassmorphism styling
│   ├── js/api.js             # Fetch HTTP client, JWT auth handlers & shims
│   ├── js/app.js             # Route guarding, dynamic navbar, toast notifications
│   ├── index.html            # Luxury skincare landing page & live routine simulator
│   ├── dashboard.html        # Comprehensive CV studio, weather context, adherence log
│   ├── recommendations.html  # Adaptive AM/PM regimens & multi-modal diagnostic panel
│   ├── products.html         # Curated catalog with formulation inspection modal
│   ├── restrictions.html     # Stage 1 Hard-filtering allergen blacklist manager
│   ├── profile.html          # Skin characteristics & lifestyle preference editor
│   ├── login.html            # User authentication
│   └── register.html         # User onboarding
├── evaluation/               # Benchmark experiments & IEEE publication scripts
│   ├── run_experiment.py     # Controlled baseline vs gated benchmark experiment
│   ├── generate_ieee_figures.py # Matplotlib IEEE-style chart generation
│   └── benchmark_comparison_results.csv # Empirical attenuation data
├── tests/                    # Pytest test suite (19 unit & integration tests)
│   ├── conftest.py           # In-memory test database fixture
│   ├── test_adaptive_recommendation.py # Tests for reliability score & gating
│   └── test_phase4.py        # Tests for CV analysis & feature extraction
├── .env.example              # Environment variables template
├── .gitignore                # Comprehensive Git secret & cache protection
├── requirements.txt          # Python dependencies
└── skincare.db               # SQLite database with pre-populated catalog
```

---

## 7. Verification & Test Suite
Run the automated test suite:
```powershell
python -m pytest
```
Output:
```
======================= 19 passed, 1 warning in 17.58s ========================
```
- Test Coverage:
  - Full authentication token generation and verification.
  - Multi-stage candidate scoring and category grouping.
  - Reliability score calculation and consistency penalty validation.
  - Gating policy thresholds (`STRONG_ADAPTATION`, `MODERATE_ADAPTATION`, `CONSERVATIVE_RETAIN`).
  - Classical CV image quality evaluation and feature extraction.

---

## 8. License & Academic Attribution
- **Degree**: Bachelor of Technology in Information Technology (B.Tech IT)
- **Project**: Final Year Project (Semester 7 Review)
- **System**: DermaAdaptive Clinical Facial Skincare Intelligence
