# ICRFCS 2027 – Complete Project Audit Report (ICRFCS-148)

**Paper Title:** Reliability-Gated Longitudinal Adaptive Skincare Recommendation: A Multimodal Context-Aware Software Framework  
**Audit Date:** 2026-12-06  
**Sources Audited:**
1. **Current Manuscript:** Latest 7-page IEEE manuscript PDF (and comparison with earlier 6-page PDF & `Main_MyPaper/` drafts).
2. **Reviewer Response Artifact:** `Response_to_Reviewers_ICRFCS_148.md` (11-page PDF).
3. **Current Project Codebase:** `d:\Important\▀▄▀ FYP_SKIN_MAIN ▀▄▀\` (`app/`, `tests/`, `evaluation/`, `skincare.db`).

---

## Executive Summary of Verification Findings

- **Critical Pipeline Bug Found (R2.1):** Quantitative `contradiction_score` is computed in `extract_evidence_components()`, and `compute_consistency_factor()` supports floats, **but `execute_adaptive_recommendation()` (`app/adaptive_engine.py:563`) still passes the Boolean `is_contradictory` flag**, leaving the live pipeline binary (`1.00` or `0.70`).
- **Artifact vs. Manuscript Mismatch:** `Response_to_Reviewers_ICRFCS_148.md` claims in past tense that manuscript Sections 1.3, 2.2, 2.3, 3.3, 4.2, 4.3, 4.5, 5.2, 5.3, 5.4, 6.3, VII, and References were already updated. **None of those changes exist in the submitted manuscript PDF yet.**
- **Test Suite Reality (R1.4):** `pytest tests/ -v` executed live during audit: **20/20 tests passed in 12.24s** (`10` in `tests/test_adaptive_recommendation.py` + `10` in `tests/test_phase4.py`). Original submitted paper reports **19** tests (`test_10_quantitative_contradiction_detection` was added later). Artifact's T1–T20 table contains inaccurate test inputs/groupings compared to actual code.
- **Dataset Distinction:** `skincare.db` contains **20 products**, **18 ingredients**, and **7 user rows** (demo/test accounts). `evaluation/run_experiment.py` uses **8 synthetic products**. **Zero real human longitudinal skincare records exist.**

---

## Detailed Audit of All 13 Reviewer Comments

### R1.1 — Justification for Five Evidence Weights and Four Adaptation Thresholds
- **Status:** `NOT IMPLEMENTED` (in manuscript & code calibration; rationale exists only in Artifact)
- **Reviewer Requirement:** Explain how the five evidence weights (`0.30, 0.25, 0.15, 0.15, 0.15`) and four thresholds (`0.75, 0.50, 0.30`) were selected, as no empirical calibration or sensitivity analysis supports them.
- **Existing Implementation:** Hardcoded constants in `app/adaptive_engine.py:62-71`.
- **Current Manuscript Coverage:** Section 4.3 & 4.4 explicitly state parameters are "pre-defined policy parameters, which have not been calibrated" and "not threshold values learned from a labeled dataset", with no architectural rationale.
- **Artifact Claim:** Claims a "recency-prioritized multimodal information hierarchy" rationale and weight/threshold sensitivity analysis were added to Section 4.3 and Section 5.4.
- **Verification Evidence:** `app/adaptive_engine.py:62-71`; Manuscript pp. 3–4; `evaluation/` has no weight/threshold sensitivity script.
- **Missing Work:** Reproducible weight sensitivity experiments, formal design rationale in manuscript Section 4.3–4.4, and honest limitation on non-empirical calibration.
- **Exact Proposed Solution:** Add defensible recency-prioritized rationale (preserving baseline weights), run reproducible weight-perturbation experiments on the synthetic scenarios, and document results + limitations in manuscript.
- **Work Required:** Experimentation, Manuscript editing, Documentation.
- **Expected Deliverable:** Weight sensitivity script + verified results table + updated manuscript Section 4.3 & 5.x.

### R1.2 — Validation Using Real Longitudinal Skincare Data (see also R2.4)
- **Status:** `NOT IMPLEMENTED` (Honest Limitation — Real Data Unavailable)
- **Reviewer Requirement:** Validate using real longitudinal skincare data instead of only seven synthetic scenarios.
- **Existing Implementation:** `skincare.db` has 20 manually curated catalogue products and 7 demo/test user records; `evaluation/run_experiment.py` uses 7 synthetic scenarios (`S1–S7`) over 8 synthetic products.
- **Current Manuscript Coverage:** Section 5.1, 6.1, 6.3 openly report 7 synthetic scenarios and acknowledge lack of a practical longitudinal dataset.
- **Artifact Claim:** Acknowledges lack of real human longitudinal data, clarifies 20-product catalogue is not a research dataset, and frames clinical validation as future work (IRB, dermatologist ground truth, multi-month cohort).
- **Verification Evidence:** `sqlite3` inspection of `skincare.db` (`products=20, ingredients=18, users=7`); `app/seed.py:76-97`; `evaluation/run_experiment.py:159-217`.
- **Missing Work:** Formal feasibility check of public datasets (confirming whether any legitimate longitudinal user-skin dataset exists under open license) and rigorous limitation/future-validation protocol in manuscript.
- **Exact Proposed Solution:** Audit public skincare/dermatology datasets cleanly (without downloading/integrating unapproved data); if none have genuine longitudinal user trajectories, formalize an honest limitation + IRB/clinical future-validation plan.
- **Work Required:** Investigation, Documentation, Manuscript editing.
- **Expected Deliverable:** Data feasibility assessment + revised Scope/Limitations/Future Work sections.

### R1.3 — Numerical Basis for Comparative Policies (Fixed 60% Blend & Continuous Scaling)
- **Status:** `NOT IMPLEMENTED`
- **Reviewer Requirement:** Clarify the numerical basis for comparative baselines, especially the fixed 60% blend and continuous reliability scaling.
- **Existing Implementation:**
  - `evaluation/run_experiment.py` only compares Ungated (`A=1.0`) vs. REL-CAS (`A=A(R)`).
  - `evaluation/run_benchmark_comparison.py` implements 5 policies (`Content-Based ML [2]`, `NCF [12]`, `MAFAR [13]` with `alpha=0.60`, `RG-MF [15]` with `r * raw_delta`, `REL-CAS`), **which contradicts the manuscript** stating baselines are "simplistic baselines and are not a replication of any algorithm found in the literature" (Section 6.3) and "not full-fledged versions of NCF, MAFAR, and RG-MF" (Section 5.2).
- **Current Manuscript Coverage:** Section 5.2 & 6.2 define Static (`0%`), Ungated (`100%`), Fixed-Weight Blend (`60%`), and Continuous Scaling (`R * Delta`) in 1 sentence each with no mathematical basis.
- **Artifact Claim:** Claims Section 5.2 was expanded with numerical and theoretical justification for each baseline.
- **Verification Evidence:** `evaluation/run_benchmark_comparison.py:88-192`; Manuscript p. 4–5 (Section 5.2, 6.2, Fig. 3).
- **Missing Work:** Reconcile `run_benchmark_comparison.py` naming/inputs with manuscript (`S6` has `raw_delta=0` in script vs `+20` in manuscript Table II & Fig. 3; `S7` has `R=0.985, Delta=+40` in script vs `R=0.900, Delta=+30` in manuscript), formalize mathematical equations for all 5 simplified policies, and justify why `0.60` (majority-update heuristic) and `R` (linear scaling) are used.
- **Exact Proposed Solution:** Create/update reproducible 5-policy comparison script matching exact manuscript scenarios, document exact equations & assumptions in Section 5.2 without claiming replication of ML papers.
- **Work Required:** Coding/Experimentation (verification script), Manuscript editing, Documentation.
- **Expected Deliverable:** Verified 5-policy comparison table/script + updated Section 5.2 & 6.2.

### R1.4 — Individual Automated Test Cases, Expected Outputs, and Coverage (19 Tests)
- **Status:** `PARTIALLY IMPLEMENTED`
- **Reviewer Requirement:** Report individual test cases, expected outputs, and coverage of the 19 automated tests.
- **Existing Implementation:** 20 pytest functions exist (`tests/test_adaptive_recommendation.py`: `test_1`–`test_10`; `tests/test_phase4.py`: `test_1`–`test_10`). Original 19 = 9 adaptive + 10 phase4 tests; `test_10_quantitative_contradiction_detection` was added later.
- **Current Manuscript Coverage:** Section 5.3 states only "All 19 automated tests for the software test suite passed without any failures being noted." No table or coverage breakdown.
- **Artifact Claim:** Presents a "20/20 Passing" table (`T1–T20`), but **inaccurately** summarizes `T2` inputs (`e_env=0.70, e_usage=0.75, e_feedback=0.75` vs actual code `e_env=0.0, e_usage=0.50, e_feedback=0.50`), `T3` inputs (`e_usage=0.25` vs actual `0.0`), and groups `T11–T20` instead of mapping the 10 individual `test_phase4.py` functions.
- **Verification Evidence:** Live run `pytest tests/ -v`: `20 passed in 12.24s`; inspected `tests/test_adaptive_recommendation.py` & `tests/test_phase4.py`.
- **Missing Work:** Exact mapping of Original 19 tests vs newly added tests, accurate expected outputs from actual code, and coverage analysis.
- **Exact Proposed Solution:** Audit all 19 original tests + new tests individually, produce a truthful specification table distinguishing original 19 vs added tests, and add it to the manuscript/response.
- **Work Required:** Testing audit, Documentation, Manuscript editing.
- **Expected Deliverable:** Accurate 19 + N test-case & coverage table + pytest execution log.

### R1.5 — Recommendation-Quality Metrics, User Feedback Evaluation, and Product Suitability
- **Status:** `NOT IMPLEMENTED` (Honest Scope Gap)
- **Reviewer Requirement:** Report recommendation-quality metrics, user feedback evaluation, and product suitability assessment.
- **Existing Implementation:** `score_product_adaptively()` & `recommendation.py` compute deterministic suitability heuristics (skin type, concern keyword match, comedogenic/irritancy, budget, ingredient/breakout exclusion). No real user feedback dataset, no Precision@k / nDCG / clinical suitability ground truth.
- **Current Manuscript Coverage:** Abstract, Section 3.3, 5.3, 6.3, VII state recommendation efficacy/accuracy/safety are not demonstrated.
- **Artifact Claim:** Reaffirms REL-CAS regulates update magnitude rather than ranking accuracy, and states IR metrics require human ground-truth data.
- **Verification Evidence:** `app/adaptive_engine.py:352-487`; `app/recommendation.py:78-175`; `skincare.db`.
- **Missing Work:** Clear separation between measurable policy-level metrics (e.g., Update Attenuation Ratio, state accuracy, exclusion determinism) vs. unmeasured ranking-quality metrics (Precision@k, nDCG, clinical suitability), plus honest reporting of what suitability heuristics exist vs what cannot be validated without user studies.
- **Exact Proposed Solution:** Define measurable policy-stability metrics clearly, document the non-diagnostic suitability limitations, and explicitly state what cannot be evaluated yet.
- **Work Required:** Analysis, Documentation, Manuscript editing.
- **Expected Deliverable:** Measurable policy-evaluation section + honest quality-metric limitation statement.

### R1.6 — Individual In-Text Citations
- **Status:** `NOT IMPLEMENTED`
- **Reviewer Requirement:** All references mentioned in the manuscript must be cited individually and appropriately.
- **Existing Implementation:** N/A (manuscript).
- **Current Manuscript Coverage:** Uses grouped ranges `[1]–[10]` (p. 1, Sec. I & 1.1) and `[1], [4], [5], [7], [10], [11]` (p. 2, Sec. 2.2). References `[3], [6], [8], [9], [15]` are never cited individually anywhere.
- **Artifact Claim:** Claims `[3], [6], [8], [9]` were cited in Sec. 2.2–2.3 and `[15]` in Sec. 1.3 & 3.3.
- **Verification Evidence:** Regex/manual audit of `paper.txt` and 7-page PDF confirms `[3], [6], [8], [9], [15]` lack individual citations.
- **Missing Work:** Individually cite and contextually describe every single reference `[1]`–`[15]` in the manuscript body.
- **Exact Proposed Solution:** Verify each reference title/topic and insert accurate individual in-text citations in Sections I–III.
- **Work Required:** Manuscript editing.
- **Expected Deliverable:** Revised manuscript with all 15 citations individually placed.

### R1.7 — Ensure All Listed References Are Cited in Manuscript
- **Status:** `NOT IMPLEMENTED`
- **Reviewer Requirement:** Every reference in the References section must be cited in the manuscript.
- **Existing Implementation:** N/A (manuscript).
- **Current Manuscript Coverage:** 15 references listed (`[1]`–`[15]`). `[15]` (*SkinAgent AI*) is completely uncited in body text; `[3], [6], [8], [9]` are only implicitly inside `[1]–[10]`.
- **Artifact Claim:** Claims all 15 references are now cited.
- **Verification Evidence:** Citation audit script output: `Uncited references: {3, 6, 8, 9, 15}` (if range `[1]-[10]` is not expanded, `[3, 6, 8, 9]` lack individual citations; `[15]` is totally absent).
- **Missing Work:** Cite `[15]` and individualize `[3], [6], [8], [9]` in manuscript body; verify reference formatting.
- **Exact Proposed Solution:** Update manuscript text and verify 1-to-1 bijection between body citations and References list.
- **Work Required:** Manuscript editing.
- **Expected Deliverable:** 100% cited bibliography verified by script.

### R1.8 — Grammar, Spelling, and Typographical Corrections
- **Status:** `NOT IMPLEMENTED`
- **Reviewer Requirement:** Proofread manuscript for grammatical, spelling, and typographical errors.
- **Existing Implementation:** N/A (manuscript).
- **Current Manuscript Coverage:** Multiple errors verified in 7-page PDF:
  - Raw LaTeX strings printed literally in Section 4.5 (p. 4): `(S_{\text{base}}(p))`, `(S_{\text{new}}(p))`.
  - Raw inline parens around symbols: `(R)`, `(\Phi_c)`, `((E_c))`, `(p)`, `(O(k))`.
  - Table I formatting defects (p. 3–4): `INSUFFICIENT` wraps to `INSUFFICIE`/`NT`; `0.50 ≤ R < 0.` and `0.30 ≤ R < 0.` clipped.
  - Grammar/typos: `Abstract-`, `Mr.N Y.Dileep Prasanth`, `"in function of"`, `"the feedbacks"`, `"with regards to"`, `"the following narrow issue"`, `"automatic tests"` vs `"automated tests"`, `"there is any insufficient evidence"`.
- **Artifact Claim:** Claims entire manuscript underwent proofreading. (Note: Artifact PDF itself renders raw LaTeX `$w_c$` literally and has `Paper ID: ICRFCS-148a` typo on p. 11).
- **Verification Evidence:** Direct visual inspection of 7-page manuscript PDF & 11-page artifact PDF.
- **Missing Work:** Full academic proofreading of manuscript and formatting cleanup of Artifact.
- **Exact Proposed Solution:** Clean all LaTeX/math rendering, Table I column widths, grammar, and typos in final manuscript & response PDF.
- **Work Required:** Manuscript & Document editing.
- **Expected Deliverable:** Proofread camera-ready manuscript and clean response document.

---

### R2.1 — Quantitative Contradiction Detection Instead of Binary Consistency Flag
- **Status:** `IMPLEMENTED BUT NOT INTEGRATED`
- **Reviewer Requirement:** Consistency factor $\Phi_c$ should incorporate a quantitative contradiction-detection mechanism rather than relying only on a binary consistency flag.
- **Existing Implementation:**
  - `extract_evidence_components()` (`app/adaptive_engine.py:191-230`) calculates `contradiction_score` in `meta["contradiction_score"]` (Case A: `improved` + `caused_breakout` -> `min(1.0, breakout_count / 1.0)` [still binary `0` or `1` for `>=1` breakout]; Case B: `needs_adjustment` + `avg_rating > 3.0` -> `(avg_rating - 3.0)/1.8` continuous in `[0, 1]`).
  - `compute_consistency_factor()` (`app/adaptive_engine.py:240-254`) computes `1.00 - 0.30 * c_val` (`[0.70, 1.00]`).
  - **HOWEVER, `execute_adaptive_recommendation()` (`app/adaptive_engine.py:563`) passes `is_contradictory` (Boolean!) instead of `meta["contradiction_score"]` (float)!** Thus the main pipeline NEVER uses the continuous score.
  - Furthermore, `AdaptiveEvidenceBreakdownDto` (`app/schemas.py`) only exposes `isContradictory: bool`, not `contradictionScore` / `consistencyFactor`, and `evaluation/run_experiment.py:247` still passes Boolean `(Phi_c < 1.0)`.
- **Current Manuscript Coverage:** Section 4.3 Eq. (2) still defines binary $\Phi_c \in \{1.00, 0.70\}$.
- **Artifact Claim:** Claims quantitative contradiction detection is already implemented and integrated in `app/adaptive_engine.py` and validated by `test_10`.
- **Verification Evidence:** `app/adaptive_engine.py:206-219, 240-254, 558-563`.
- **Missing Work:** Fix pipeline integration so `contradiction_score` reaches `calculate_reliability_score()`, refine Case A scaling if warranted (e.g., proportion of breakouts in window + severity/rating), expose score cleanly, add end-to-end integration tests, and update manuscript Eq. (2) & Table II.
- **Exact Proposed Solution:** Integrate quantitative `contradiction_score` end-to-end in `execute_adaptive_recommendation()`, verify Case A/B mathematical continuity, test via integration tests, and document in manuscript.
- **Work Required:** Coding, Testing, Manuscript editing, Artifact update.
- **Expected Deliverable:** Working continuous $\Phi_c$ pipeline + integration tests + updated Eq. (2).

### R2.2 — Clear and Reproducible Normalization Rules for All Five Evidence Channels
- **Status:** `IMPLEMENTED BUT NOT DOCUMENTED` (with minor edge-case validation gaps)
- **Reviewer Requirement:** Clearly define evidence normalization across all five channels for consistent, reproducible reliability scores.
- **Existing Implementation:** `extract_evidence_components()` (`app/adaptive_engine.py:94-186`):
  - $E_c$: `0.5 * clamp(quality_score / 100.0, 0, 1) + 0.5 * mean(confidence)` (fallback `0.35` if no `current_analysis`, or `mean_conf=0.35` if no valid confidences). **Gap:** `f.confidence` is NOT clamped to `[0.0, 1.0]`, and final `e_current` is not clamped.
  - $E_h$: `0->0.00, 1->0.35, 2->0.70, >=3->1.00`.
  - $E_e$: `None->0.00; temp+humid->0.70; +UV or AQI->0.85; +both->1.00` (Note: `api.py` / `seed.py` may store `env_context` without AQI, and `temperature`/`humidity` aren't range-validated here).
  - $E_u$: 30-day count via `UsageLog.created_at >= cutoff_date`: `0->0.00, 1-2->0.25, 3-6->0.50, 7-13->0.75, >=14->1.00`. (Note: uses `created_at` rather than `log_date`).
  - $E_f$: total `Feedback` count: `0->0.00, 1-2->0.50, 3-4->0.75, >=5->1.00`.
- **Current Manuscript Coverage:** Section 4.2 states only "formulated as five normalized channels whose value lies between 0 and 1." No equations or step rules.
- **Artifact Claim:** Claims a formal specification table was added to Section 4.2.
- **Verification Evidence:** `app/adaptive_engine.py:94-186`; Manuscript p. 3.
- **Missing Work:** Add explicit clamping for `f.confidence` & edge-case tests (`<0`, `>1`, `NaN`/missing), verify reproducibility, and add the exact normalization table to manuscript Section 4.2.
- **Exact Proposed Solution:** Harden normalization edge cases in `adaptive_engine.py`, add unit tests, and document exact piecewise formulas in Section 4.2.
- **Work Required:** Minor coding, Testing, Manuscript editing.
- **Expected Deliverable:** Hardened normalization + edge-case tests + Section 4.2 normalization table.

### R2.3 — Sensitivity Analysis of Four Adaptation Thresholds
- **Status:** `NOT IMPLEMENTED` (in manuscript & repo; only ad-hoc terminal print done earlier)
- **Reviewer Requirement:** Evaluate four-state adaptation thresholds (`0.75, 0.50, 0.30`) through sensitivity analysis to determine impact on recommendation stability.
- **Existing Implementation:** No sensitivity analysis script or output exists in `evaluation/`.
- **Current Manuscript Coverage:** Zero sensitivity analysis.
- **Artifact Claim:** Reports a 7-scenario table under `±0.05` and `±0.10` threshold perturbations, claiming "100% of test scenarios (7/7) retain their exact adaptation state" under `±0.05`. Note: boundary scenarios (`R` near `0.75, 0.50, 0.30`) were NOT tested!
- **Verification Evidence:** `evaluation/` directory listing; Manuscript pp. 4–5.
- **Missing Work:** Reproducible Python sensitivity script in `evaluation/` testing threshold variations across both the 7 scenarios AND boundary cases (`R ∈ {0.29, 0.30, 0.49, 0.50, 0.74, 0.75}`), honestly reporting state flip rates where boundary cases DO flip!
- **Exact Proposed Solution:** Build reproducible sensitivity experiment in `evaluation/`, record exact flip rates & score-change stability, and add verified tables/discussion to manuscript Section 5.4.
- **Work Required:** Experimentation, Manuscript editing, Artifact correction.
- **Expected Deliverable:** Reproducible sensitivity script + CSV/JSON results + manuscript sensitivity subsection.

### R2.4 — Validate Framework Using Real Longitudinal Skincare Data
- **Status:** `NOT IMPLEMENTED` (Identical to R1.2; Honest Limitation)
- **Summary:** Same root gap and plan as **R1.2**. No real longitudinal user dataset exists in the project.

### R2.5 — Score-Boundary Constraints
- **Status:** `IMPLEMENTED BUT NOT DOCUMENTED` (in adaptive engine; missing in standard recommendation & manuscript)
- **Reviewer Requirement:** Include score-boundary constraints to prevent adapted product scores from exceeding predefined limits.
- **Existing Implementation:** `app/adaptive_engine.py:480` clamps `final_score_val = max(min(base_score + (adaptive_weight * raw_delta), 100.0), 5.0)` (excluded products return `0.00`). Note: `base_score` itself can mathematically range from `-15.0` to `90.0` (exact skin `30` + concern `30` + low comedo `10` + low irrit `10` + budget `10` = `90`; or high comedo `-15`), and `raw_delta` can range from `-42.0` to `+60.0` (`+25 + 20 + 15`), so `S_base + A*Delta` could reach `150.0` or `-57.0` without clamping! Also `app/recommendation.py` (standard non-adaptive recommender) does NOT clamp scores.
- **Current Manuscript Coverage:** Section 4.5 Eq. (5) is unclamped: `S_final(p) = S_base(p) + A(R) * Delta(p)`.
- **Artifact Claim:** Claims Eq. (5) was updated with `clamp(..., 5.0, 100.0)`.
- **Verification Evidence:** `app/adaptive_engine.py:370-486`; Manuscript p. 4.
- **Missing Work:** Explicit boundary unit/pipeline tests for `<5.0`, `5.0`, `100.0`, and `>100.0`, plus updating Eq. (5) in manuscript.
- **Exact Proposed Solution:** Verify clamping across extreme boundary inputs (including `RETAIN_PREVIOUS` and excluded `0.00`), add boundary tests, and update Section 4.5 Eq. (5) in manuscript.
- **Work Required:** Testing, Manuscript editing.
- **Expected Deliverable:** Boundary test cases + updated Eq. (5) in manuscript.

---

## Additional Genuine Technical & Manuscript Problems Found

1. **Author Order Conflict (CRITICAL Conference Rule):**
   - Earlier 6-page PDF (`media_1795104086023_41593022.pdf`) lists: `1. Mr.R.T.Dinesh Kumar, 2. Mr.N Y.Dileep Prasanth, 3. Mr.M.Sabari Giri`.
   - Latest 7-page PDF lists: `1. Mr.N Y.Dileep Prasanth, 2. Mr.M.Sabari Giri, 3. Mr.R.T.Dinesh Kumar`.
   - Acceptance email (`acceptance.txt:47`) states: *"Kindly note that no changes to the author list will be permitted once a manuscript has been accepted."* Must confirm which order matches the original ICRFCS submission.
2. **Evaluation Script vs. Manuscript Discrepancy:**
   - `evaluation/run_experiment.py` and `evaluation/run_benchmark_comparison.py` differ from Manuscript Table II & Fig. 3 on `S6` (`Delta=0` vs `+20`) and `S7` (`R=0.985, Delta=+40` vs `R=0.900, Delta=+30`), and `run_benchmark_comparison.py` attributes baselines to `[2], [12], [13], [15]` directly despite manuscript disclaimers.
3. **Seed Data Typo (`app/seed.py:90`):**
   - Looks up `"Rice Bran Extract"` instead of `"Oryza Sativa (Rice) Bran Extract"`, silently falling back to duplicate `"Glycerin"`. Also `seed.py` does not create missing `Product` rows (relies on pre-populated `skincare.db`).
4. **Security Findings (Separate — Do Not Fix Without Approval):**
   - `app/api.py:474, 491`: `/api/quality-check` and `/api/analyze-face` have no mandatory `get_current_user` authentication (`analyze-face` manually parses optional header and allows unauthenticated saves with `user_id=None`).
   - `app/auth.py:13`: Hardcoded fallback `JWT_SECRET` string if environment variable is missing.
   - `app/main.py:31-37`: `CORSMiddleware` configures `allow_origins=["*"]` with `allow_credentials=True`.
   - `app/api.py:575, 615, 679, 780, 849`: Authenticated user-history endpoints DO enforce `user_id == current_user.id` properly (verified by `test_phase4.py`).
5. **Older Files in `Main_MyPaper/`:**
   - `Main_MyPaper/*.docx` and `OverLeaf_IEEE_1.pdf` are older drafts with the previous title (`AI-Driven Personalized Skincare Recommendation...`), NOT the latest submitted REL-CAS manuscript. We need to know where the editable `.docx`/`.tex` source of the 7-page REL-CAS manuscript is stored before Step 12.
