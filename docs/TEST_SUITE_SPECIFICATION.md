# Automated Test Suite Specification & Coverage (ICRFCS-148)

**Execution Evidence:** `pytest tests/ -v --tb=short` → **23 passed, 0 failed** (verified 2026-12-06).  
**Suite Breakdown:**
- **Original 19 Tests (Submitted Manuscript):** `test_1`–`test_9` (`tests/test_adaptive_recommendation.py`) + `test_1`–`test_10` (`tests/test_phase4.py`).
- **Added During Camera-Ready Revision (4 Tests):** `test_10`–`test_13` (`tests/test_adaptive_recommendation.py`).
- **Current Total:** **23 automated tests**.

---

## Part A: Original 19 Automated Tests

### A1. REL-CAS Adaptive Engine Tests (`tests/test_adaptive_recommendation.py`)

| ID | Test Function | Input Condition | Expected Output & Assertions | Component / Equation Covered |
|---|---|---|---|---|
| **T1** | `test_1_high_reliability_strong_adaptation` | 3 analyses (`Q=94`, `conf=0.92`, redness increasing), env (`32.5°C`, `80%` hum, `UV 7.5`, `AQI 45`), 15 usage logs, 5 feedbacks | $E_c=0.93, E_h=1.0, E_e=1.0, E_u=1.0, E_f=1.0$; $R=0.9790$ (`HIGH`), `STRONG_ADAPTATION`, $A(R)=1.00$, `DECLINING`, `retainedPrevious=False`, $S_{\text{final}}$ verified | Eq. (1), (3), (5), full pipeline, Cica boost |
| **T2** | `test_2_moderate_reliability_adaptation` | 2 analyses (`Q=75`, `conf=0.80`), no env, 4 usage logs, 1 feedback | $E_c=0.775, E_h=0.70, E_e=0.0, E_u=0.50, E_f=0.50$; $R=0.5575$ (`MEDIUM`), `MODERATE_ADAPTATION`, $A(R)=0.50$, $S_{\text{final}}$ verified | Eq. (1), (3), (5) half-weight gating |
| **T3** | `test_3_low_reliability_conservative_adaptation` | 1 analysis (`Q=72`, `conf=0.85`), no env, 0 logs, 0 feedbacks | $E_c=0.785, E_h=0.35, E_e=0.0, E_u=0.0, E_f=0.0$; $R=0.3230$ (`LOW`), `CONSERVATIVE_ADAPTATION`, $A(R)=0.20$, $S_{\text{final}}$ verified | Eq. (1), (3), (5) conservative 20% gating |
| **T4** | `test_4_insufficient_historical_data_handling` | New user: 0 analyses, 0 env, 0 logs, 0 feedbacks | $E_c=0.35, E_h=0.0$; $R=0.1050 < 0.30$ (`INSUFFICIENT`), $A(R)=0.00$, `INSUFFICIENT_DATA` | Cold-start & zero-evidence floor |
| **T5** | `test_5_missing_environmental_data_reduces_reliability` | Two identical users (`Q=85`, `conf=0.85`): one with full env, one without | $R_{\text{env}}=0.4925 > R_{\text{no\_env}}=0.3425$; $E_e \in \{1.00, 0.00\}$; $\Delta R = 0.1500$ ($w_e=0.15$) | Environmental channel isolation & weight |
| **T6** | `test_6_conflicting_evidence_inconsistency_penalty` | 2 analyses (`improved`), `ProgressRecord=improved`, 1 feedback with `caused_breakout=True` on product `id=1` | `isContradictory=True`; product `id=1` excluded from `allRankedProducts` | Contradiction flag & adverse-event hard exclusion |
| **T7** | `test_7_existing_recommendation_and_history_preserved` | Generate baseline rec → run adaptive with 0 evidence → add 1 analysis (`Q=85, conf=0.88`) → re-run adaptive | Step 3: `RETAIN_PREVIOUS`, $A(R)=0.00$, `retainedPrevious=True`; Step 4: `retainedPrevious=False`, $A(R)>0$; history length $\ge 2$ | Retain-previous rule & history persistence |
| **T8** | `test_8_feedback_ordering_contradiction_regression` | Out-of-order `feedback_date` insertions with old vs recent breakouts and ratings (`2.0` vs `5.0`) | Strict latest-3 chronological ordering (`feedback_date DESC, id DESC`); `is_contra` matches only latest-3 state | Temporal windowing regression safety |
| **T9** | `test_9_zero_confidence_handling_regression` | `SkinAnalysis` with `conf=[0.0]`, `[0.0, 0.8]`, empty features, `conf=None`, `[0.8, 0.9]` | Exact $E_c$: `0.40`, `0.70`, `0.575`, `0.575`, `0.875` | Zero-confidence inclusion vs null fallback (`0.35`) |

### A2. Longitudinal, Context & Security Integration Tests (`tests/test_phase4.py`)

| ID | Test Function | Input Condition | Expected Output & Assertions | Component Covered |
|---|---|---|---|---|
| **T10** | `test_1_analysis_history_belongs_to_correct_user` | User creates `SkinAnalysis` + feature → `GET /api/analyses/history` | HTTP 200; returned list includes created `analysis.id` | Analysis history ownership |
| **T11** | `test_2_another_user_cannot_access_analysis_history` | Owner creates analysis; Intruder requests list & single ID | List empty (`len == 0`); direct ID request returns HTTP 403/404 | Cross-user analysis access control |
| **T12** | `test_3_baseline_is_selected_correctly` | 1 analysis (`oiliness=0.70`) → `GET /api/progress` | HTTP 200; `analysisCount=1`, `baselineAnalysisId` matches, `overallStatus="baseline_established"` | Baseline progress initialization |
| **T13** | `test_4_current_vs_baseline_delta_is_correct` | 2 analyses (`redness: 0.50 -> 0.35`) → `GET /api/progress` | HTTP 200; `delta=-0.1500`, `direction="decreased"` | Longitudinal delta computation |
| **T14** | `test_5_progress_endpoint_works` | Authenticated new user → `GET /api/progress` | HTTP 200; `success=True` | Progress API availability |
| **T15** | `test_6_environment_storage_retrieval_works` | Profile location Mumbai → `GET /api/environment/current` & `/history` | HTTP 200; `"temperature"` present; history length $\ge 1$ | Weather context pipeline |
| **T16** | `test_7_usage_log_creation_works` | `POST /api/usage` (`product_id`, `time_of_day="PM"`) | HTTP 201; saved `productId` and `"PM"` match | Usage adherence persistence |
| **T17** | `test_8_feedback_creation_works` | `POST /api/feedback` (`rating=4`, `caused_breakout=False`) | HTTP 201; `rating=4`, `causedBreakout=False` | User feedback persistence |
| **T18** | `test_9_recommendation_history_works` | `PUT /api/skin-profile` → `POST /api/recommendations/generate` → `GET /history` | HTTP 200/201; history contains generated `id` | Standard recommendation persistence |
| **T19** | `test_10_cross_user_isolation_for_all_history` | User 1 logs usage & feedback; User 2 queries `/usage/history` & `/feedback/history` | User 2 sees `0` usage logs and `0` feedbacks | Multi-user data isolation |

---

## Part B: Newly Added Tests During Camera-Ready Revision (4 Tests)

| ID | Test Function | Input Condition | Expected Output & Assertions | Reviewer Comment Addressed |
|---|---|---|---|---|
| **T20** | `test_10_quantitative_contradiction_detection` | `compute_consistency_factor()` on `0.0, 0.25, 0.50, 0.75, 1.0`, bools, `-0.5, 1.5` | Exact $\Phi_c$: `1.00, 0.925, 0.85, 0.775, 0.70`, clamped outside `[0,1]` | **R2.1** (Continuous $\Phi_c$) |
| **T21** | `test_11_pipeline_quantitative_contradiction_integration` | End-to-end `POST /api/recommendations/adaptive` with Case B (`needs_adjustment`, avg rating `4.0`) & Case A (`improved`, `1/3` breakout) | Case B: `C=0.5556, Phi_c=0.8333`; Case A: `C=0.3333, Phi_c=0.9000`; $R$ matches continuous scaling | **R2.1** (End-to-end integration) |
| **T22** | `test_12_evidence_normalization_edge_cases_and_reproducibility` | Out-of-range quality (`150`, `-20`), confidences (`-0.4, 1.8, NaN`), invalid humidity (`150`), negative UV/AQI, repeated calls | Safely clamped to `[0,1]`; invalid env ignored; bit-identical repeat outputs | **R2.2** (Normalization robustness) |
| **T23** | `test_13_score_boundary_constraints` | Unit + pipeline scores exceeding `100.0` (`135.0`), below `5.0` (`-57.0`), exact `5.0` & `100.0`, excluded `0.0` | Clamped strictly to `[5.0, 100.0]`; excluded = `0.0`; pipeline ranked items all in `[5.0, 100.0]` | **R2.5** (Score boundaries) |

---

## Coverage Summary
- **Core REL-CAS Equations (Eq. 1–5):** Covered by **T1–T9, T20–T23**.
- **Longitudinal & Context Subsystems:** Covered by **T12–T18**.
- **Security & Multi-User Isolation:** Covered by **T10, T11, T19**.
- **Scope Honesty:** These 23 tests verify deterministic software correctness, boundary enforcement, and data isolation; they do **not** measure clinical efficacy or human ranking satisfaction (R1.5).
