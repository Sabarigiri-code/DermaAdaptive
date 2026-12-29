# Step 11: Manuscript Proofreading & Notation Standardization Report (R1.8)

**Addresses Reviewer Comment:** R1.8 (*"Proofread the manuscript to correct grammatical, spelling, and typographical errors."*)  
**Audited Manuscript:** Accepted 7-page PDF uploaded in Step 11 (cross-checked with 6-page draft `media_1795104086023_41593022.pdf` and Acceptance Letter `media_1796551156778_a2f7c61b.pdf`).

---

## 1. Critical Header, Layout & Typography Bugs

| # | Location | Observed Issue in Uploaded 7-Page PDF | Required Fix for Step 12 |
|---|---|---|---|
| **L1** | **Page 1 Authors** | Order is `Mr.N Y.Dileep Prasanth`, `Mr.M.Sabari Giri`, `Mr.R.T.Dinesh Kumar` — **DOES NOT match Acceptance Letter** (`R.T.Dinesh Kumar, N Y.Dileep Prasanth, M.Sabari Giri`), includes non-IEEE `Mr.` titles, and lacks spaces after `Mr.` and initials (`Mr.N Y.`, `Mr.M.`, `Mr.R.T.`). | Restore exact Acceptance Letter order & clean IEEE style: `R. T. Dinesh Kumar`, `N. Y. Dileep Prasanth`, `M. Sabari Giri` (confirming zero author list change post-acceptance). |
| **L2** | **Page 1 Keywords** | Mixed case & missing hyphen: `Keywords: Personalized skincare, reliability gating, longitudinal adaptation, Multimodal Recommendation, Context Aware Recommendation`. | Standardize IEEE lowercase & hyphenation: `Index Terms—Personalized skincare, longitudinal adaptation, reliability gating, multimodal recommendation, context-aware recommendation, ingredient matching.` |
| **L3** | **Page 3–4 Table I** | Table I splits awkwardly across Page 3 and Page 4; Col 1 clips `0.50 ≤ R < 0.` and `0.30 ≤ R < 0.` (hiding `0.75` and `0.50`!), and Col 2 wraps `INSUFFICIEN` / `T` mid-word. | Keep Table I together on one page, widen Col 1 & Col 2 slightly so `0.50 <= R < 0.75`, `0.30 <= R < 0.50`, and `INSUFFICIENT` render cleanly on single lines. |
| **L4** | **Page 4 Eq. (4)–(5)** | Equations (4) and (5) render function arguments with vertical-bar-like parentheses `Δ|p| = S_new|p| - S_base|p|` and `S_final|p| = S_base|p| + A|R|Δ|p|` due to Word math formatting. | Re-format Equations (4) and (5) cleanly so standard rounded parentheses `(p)` and `(R)` display unmistakably. |
| **L5** | **Page 7 Overflow** | Only 3 references (`[13]–[15]`) spill onto Page 7 (creating a near-empty trailing page vs tight 6-page layout). | Target clean 6-page (or balanced full-page if camera-ready revision tables require 7–8 pages) formatting without orphan trailing lines. |

---

## 2. Raw LaTeX Leaks & Mathematical Notation Standardization

| Location | Current Printed Text | Issue | Standardized Replacement |
|---|---|---|---|
| **Sec. 4.2 (p. 3)** | `Current evidence ((E_c)):`, `Historical evidence ((E_h)):`, `Environmental evidence ((E_e)):`, `Usage evidence ((E_u)):`, `Feedback evidence ((E_f)):` | Unrendered `_c.._f` underscores + redundant double parentheses `((...))`. | Use proper formatted symbols with single parentheses: `(E_c)` formatted as *$E_c$*, *$E_h$*, *$E_e$*, *$E_u$*, *$E_f$* (no literal underscores or double brackets). |
| **Sec. 4.3 (p. 3)** | `Here, (R) stands for ... while (Φ_c) stands for ...` | Stray parentheses around standalone math symbols + unrendered `_c`. | `Here, R denotes the overall reliability score, and Φ_c denotes the consistency factor.` (with properly subscripted italic *R* and *$\Phi_c$*). |
| **Sec. 4.4 (p. 3)** | `...the adaptation factor (A(R)).` | Redundant outer parentheses `(A(R))`. | `...the adaptation factor A(R).` |
| **Sec. 4.5 (p. 4)** | `Let (p) stand for a candidate product, (S_{\text{base}}(p)) its current score, and (S_{\text{new}}(p)) the suggested score...` | **Severe typo:** Raw unrendered LaTeX `S_{\text{base}}(p)` and `S_{\text{new}}(p)` printed verbatim! | Render properly with Word equations / formatted subscripts: *p*, *$S_{\text{base}}(p)$*, and *$S_{\text{new}}(p)$*. |
| **Sec. 4.5 (p. 4)** | `In the case of (A(R)=1.00)... When (A(R)=0.50)... while (A(R)=0.20)... In the case of (A(R)=0.00)...` | Redundant parentheses wrapping inline equalities. | Remove extra outer parentheses: `When A(R) = 1.00, ... When A(R) = 0.50, ... whereas A(R) = 0.20 ... When A(R) = 0.00, ...`. |
| **Sec. 4.6 (p. 5)** | `...weighted reliability score on (k) evidence channels, the time complexity will be (O(k)).` | Stray parentheses around `(k)` and `(O(k))`. | `...across k evidence channels, the gating time complexity is O(k).` |
| **Sec. 4.6 & Alg. 1 (p. 4)** | `using Eq. (2)` / `using Equation (1)` / `according to equation (3)` / `according to equation (4)` / `using equation (5)` | Mixed capitalization and abbreviations (`Eq.` vs `Equation` vs `equation`). | Standardize per IEEE style: `Eq. (n)` everywhere in mid-sentence (or `(1)–(5)`), `Equation (n)` only if starting a sentence. |
| **Sec. 4.1 (p. 2–3)** | `REL-CAS (Deterministic Software Framework for Reliability-Gated Longitudinal Adaptive Skincare Recommendation)` | Acronym letters do not match expansion (`D-S-F-R-L-A-S-R` != `REL-CAS`). | Align expansion cleanly with manuscript title & acronym: `REL-CAS (Reliability-Gated Longitudinal Context-Aware Skincare framework)` or state `REL-CAS, the proposed reliability-gated longitudinal adaptive skincare framework`. |

---

## 3. Terminology Standardization (Across Full Manuscript)

| Inconsistent Variants Currently Used | Standardized Term for Entire Manuscript |
|---|---|
| `skin care` (Sec. I, 2.5, 6.3) vs `skincare` (Abstract, Title, Keywords, Sec. 1.1–7) | **`skincare`** everywhere |
| `data set` (Sec. 6.3) vs `dataset` (Sec. 2.3, 4.4) | **`dataset`** everywhere |
| `feedbacks` (Sec. 1.1), `evidences` (Sec. 4.3) | Uncountable academic English: **`feedback`**, **`evidence`** (or **`evidence channels`**) |
| `automated tests` / `automated software testing` (Abstract, 3.2, 5.3) vs `automatic tests` (Sec. 6.3) | **`automated tests`** / **`automated software tests`** |
| `adaptation factor` (4.4, Table I) vs `adaptation modifier` (Sec. 5.1) | **`adaptation factor`** (A(R)) |
| `Fixed-Weight Mix` (Sec. 5.2) vs `Fixed-Weight Blend` (Sec. 6.2, Fig. 3) | **`Fixed-Weight Blend`** |
| `[1]–[10]` (en-dash, Sec. I) vs `[1]-[10]` (hyphen, Sec. 1.1) | Eliminated per R1.6; individual brackets `[1], [2], ...` |
| Unverified informal `supremacy` (Sec. VII) | **`superiority`** / **`comparative effectiveness`** |

---

## 4. Section-by-Section Grammatical, Spelling & Style Corrections (R1.8)

| Section | Original Text (Verbatim from 7-Page PDF) | Proofread Corrected Text |
|---|---|---|
| **Abstract** (p. 1) | `In this paper, REL-CAS, which is a deterministic reliability-gating approach to adapting the skincare recommendations over time, has been proposed.` | `In this paper, we propose REL-CAS, a deterministic reliability-gating framework for regulating longitudinal skincare recommendation updates.` |
| **Sec. I** (p. 1) | `The skin care products recommendation systems using AI consider facial analysis, information about the products, ingredients used, and user reviews [1]–[10].` | `AI-based skincare product recommendation systems incorporate facial analysis, product attributes, ingredient profiles, and user reviews [individual refs].` |
| **Sec. 1.1** (p. 1) | `environmental information might be absent, and the feedbacks may not coincide with the rest of the data.` | `environmental context may be absent, and user feedback may conflict with other signals.` |
| **Sec. 1.3** (p. 2) | `...maintaining the current recommendation if there is any insufficient evidence.` | `...retaining the prior recommendation when evidence is insufficient.` |
| **Sec. 2.2** (p. 2) | `The current techniques combine facial recognition and skin features with the details of the product along with the preferences of the users in order to guide users in choosing their skincare products` | `Existing approaches combine facial analysis and skin traits with product metadata and user preferences to guide product selection` |
| **Sec. 2.5** (p. 2) | `Multimodal processing under consideration of reliability has been also investigated in the field of teledermatology [14]; however, this problem is not the same as consumer skin care product ranking.` | `Reliability-aware multimodal processing has also been investigated in teledermatology [14]; however, lesion classification differs from longitudinal consumer skincare product ranking.` |
| **Sec. 2.5** (p. 2) | `...four adaptation modes, and a retain previous strategy.` | `...four adaptation states, and a retain-previous fallback strategy.` |
| **Sec. 3.1** (p. 2) | `...new skin data, environmental data, use information, and user feedback.` / `The question that we are concerned with is regulation of recommendation-score updating...` / `In case of lack of evidence, the system must be able to retain the existing recommendation.` | `...new skin assessments, environmental conditions, usage records, and user feedback.` / `This work addresses the regulation of recommendation-score updates...` / `When evidence is lacking, the system must retain the existing recommendation.` |
| **Sec. 4.1** (p. 3) | `...controls the update process of the recommendation score in function of the reliability of the evidence base.` / `...computes a reliability score, performs consistency correction, and selects adaptation state.` | `...regulates recommendation-score updates as a function of evidence reliability.` / `...computes a reliability score, applies consistency adjustment, and selects an adaptation state.` |
| **Sec. 4.1** (p. 3) | `...making it possible to retain the recommendation value when there is any.` | `...enabling retention of the prior recommendation score when one exists.` |
| **Sec. 4.2** (p. 3) | `The reliability of the current evidence with regards to the skin.` / `The reliability of the environmental evidence which can be utilized for skincare.` / `feedback available with regard to the skin.` | `Reliability of the current skin assessment.` / `Reliability of environmental context data relevant to skincare.` / `Reliability of user feedback regarding product outcomes.` |
| **Sec. 4.3** (p. 3) | `while the least influential ones are environmental, usage, and feedback evidences with the equal weights of 0.15.` | `whereas environmental, usage, and feedback channels carry equal lower weights of 0.15 each.` |
| **Sec. 4.4** (p. 3) | `four distinct states for defining the extent of implementation of the recommendation-score update.` | `four discrete states governing the magnitude of the recommendation-score update.` |
| **Sec. 5.1** (p. 5) | `seven artificial scenarios have been employed such as the ones involving strong evidence...` / `adaptation modifier` | `seven synthetic scenarios were constructed, representing strong evidence...` / `adaptation factor` |
| **Sec. 5.2** (p. 5) | `namely Static Policy, Ungated Update, Fixed-Weight Mix, and Continuous Reliability Scaling.` | `namely Static Policy, Ungated Update, Fixed-Weight Blend, and Continuous Reliability Scaling.` |
| **Sec. 6.1** (p. 5) | `In the same vein, scenarios S2 and S3 are classified into the MEDIUM category, and 50% of the suggested change is applied...` / `whereas S6 has zero adaptation factor.` | `Similarly, scenarios S2 and S3 fall into the MEDIUM state, applying 50% of the suggested change...` / `whereas S6 receives a zero adaptation factor (A(R) = 0.00).` |
| **Sec. 6.3** (p. 5) | `practical longitudinal skin care data set.` / `All 19 automatic tests succeeded; however, this does not prove the effectiveness or accuracy...` | `real-world longitudinal skincare dataset.` / *(Update per Steps 1–4)* `All 23 automated tests passed; however, software verification does not establish clinical efficacy or predictive recommendation accuracy.` |
| **Sec. VII** (p. 6) | `The recommendation validity, efficacy, and supremacy against previously published algorithms were not demonstrated.` / `tune the parameters based on appropriate data and compare REL-CAS with the reference approaches on an equal footing. Additionally, it is necessary to test the runtime, stability updates, data quality and usability...` | `Predictive validity, clinical efficacy, and comparative superiority over learning-based baselines were not established.` / `calibrate parameters on suitable empirical data, and benchmark REL-CAS against existing methods under controlled protocols. Further evaluation of runtime latency, update stability, data quality, and usability is also required...` |
