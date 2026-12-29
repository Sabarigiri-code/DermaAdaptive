# Step 10: Citation Verification & Literature Comparison Matrix (ICRFCS-148)

**Addresses Reviewer Comments:** R1.6 (*"All references mentioned in the manuscript must be cited individually and appropriately"*), R1.7 (*"Ensure that all references listed in the References section are cited in the manuscript"*), and Bib Verification.  
**Manuscript Audited:** Submitted 6-page IEEE camera-ready draft (`media_1795104086023_41593022.pdf`, pages 1–6).  
**Primary Sources Verified:** All 15 full-text PDFs `[1]–[15]` directly inspected.

---

## 1. In-Text Citation Audit (R1.6 & R1.7)

| Location in 6-Page Manuscript | Current Text / Citations | Issue Found (R1.6 / R1.7) | Required Revision for Step 12 |
|---|---|---|---|
| **Sec. I** (Intro, p. 1) | `...user reviews [1]–[10].` | **Violates R1.6:** Range citation `[1]–[10]` groups systems together instead of individual citations; also mixes `[6]` (a survey paper) and `[2]` (ingredient-only CBF, no facial analysis) with CV-based recommenders. | Split into individual brackets accurately scoped: cite `[6]` as survey/review; `[2]` for ingredient-based CBF; `[1], [3], [4], [5], [7], [8], [9], [10], [11]` individually for visual/skincare recommendation. |
| **Sec. 1.1** (Challenges, p. 1) | `...ingredient-based product match [1]-[10].` | **Violates R1.6:** Range citation `[1]-[10]` (plus inconsistent hyphen `-` vs en-dash `–`). | Replace with explicit individual citations matching each technique (`[1]`, `[2]`, `[3]`, `[4]`, `[5]`, `[7]`, `[8]`, `[9]`, `[10]`, and survey `[6]`). |
| **Sec. 1.2** (Multimodal & Context-Aware, p. 1) | `...neural collaborative filtering and attention-based recommendation ... [12], [13]` | **Inaccurate Attribution (R1.6):** `[12]` (MAFAR) uses multisource attention + RL; **`[13]` (DermalSense AI) is rule-based SkinSAFE + 7-day feedback, NOT neural CF or attention.** Meanwhile `[3]` uses CNN + LSTM/BERT + UBCF/IBCF. | Cite `[12]` for attention-based multisource fusion/RL, `[3]` for CNN+NLP+CF hybrid, `[13]` for rule-based ingredient filtering with 7-day feedback, and `[15]` for safety-grounded non-diagnostic agentic orchestration without longitudinal update regulation. |
| **Sec. 1.3** (Positioning, p. 1) | `The literature on reliability-aware processing already exists [14].` | **Valid (`[14]` = RG-MF).** | Keep `[14]` individually; contrast clearly with non-diagnostic longitudinal gating (`REL-CAS`) vs `[14]` (lesion classification) and `[15]` (agentic orchestration). |
| **Sec. II (2.1)** (p. 2) | `...1,472 Sephora products ... [2].` | Valid `[2]`. Opportunity to also cite `[13]` (SkinSAFE safety filtering) cleanly here. | Keep `[2]` and add `[13]` individually where ingredient safety/filtering is discussed. |
| **Sec. II (2.2)** (p. 2) | `...skincare products [1], [4], [5], [7], [10], [11].` | **Omits `[8]` and `[9]`** (both use CNN facial/acne analysis for skincare recommendations); `[6]` (review) and `[3]` (CNN+NLP+CF) also left out of Sec. II! | Explicitly cite `[1]`, `[3]`, `[4]`, `[5]`, `[7]`, `[8]`, `[9]`, `[10]`, `[11]` individually with brief exact descriptors (e.g., ontology `[8]`, TF-IDF/EfficientNet `[9]`, weather API `[11]`). |
| **Sec. II (2.3–2.5)** (p. 2) | `2.3` has **0 citations**; `2.4` cites `[12]`; `2.5` cites `[14]`. | **`[15]` (*SkinAgent AI*) is COMPLETELY UNCITED anywhere in the entire manuscript (violates R1.7!).** `[3], [6], [8], [9]` were never cited individually anywhere (only hidden inside `[1]–[10]`). | Add `[6]` (survey) and `[3]` (CF/NLP learning) in `2.1`/`2.3`; add `[13]` and `[15]` in `2.4`/`2.5` (noting `[15]` provides bounded safety/tool orchestration yet explicitly leaves longitudinal outcomes unmeasured). |

### Reference Coverage Matrix (`[1]`–`[15]`)

| Ref | First Author & Year | Individually Cited in 6-Page Draft? | Exact Venue / DOI Check vs Uploaded PDF | Action Needed |
|---|---|---|---|---|
| **[1]** | A. Sindhu *et al.*, 2025 | Sec. 2.2 (and in `[1]–[10]`) | Matches ICAECA 2025 (`10.1109/ICAECA63854.2025.11012227`) | Remove `[1]–[10]` range; keep individual citations |
| **[2]** | M. Vinutha *et al.*, 2024 | Sec. 2.1 (and in `[1]–[10]`) | Matches CONIT 2024 (`10.1109/CONIT61985.2024.10626458`) | Remove `[1]–[10]` range; keep in 2.1 |
| **[3]** | G. N. Nirupama & S. K. Hegde, 2026 | **NO** (only inside `[1]–[10]`) | Matches ESIC 2026 (`10.1109/ESIC68176.2026.11496207`, pp. 841–846) | **Add individual citation `[3]`**; optionally format 1st author `Nirupama G N` / `G. N. Nirupama` + pages |
| **[4]** | H. M. W. T. C. B. Samarakoon *et al.*, 2023 | Sec. 2.2 (and in `[1]–[10]`) | Matches IISEC 2023 (`10.1109/IISEC59749.2023.10391033`) | Keep individual citation `[4]` |
| **[5]** | I. Perumal *et al.*, 2025 | Sec. 2.2 (and in `[1]–[10]`) | **Bib Incomplete:** PDF lists 6 authors (`I. Perumal, P. Kalaivani, A. Naveenkumar, V. Saran, K. Sriram, and N. Suruthi`, pp. 1086–1091), Bib dropped last 3! | **Fix Bib `[5]` authors** + individual citations |
| **[6]** | **R. Chouhan** & S. Barde, 2024 | **NO** (only inside `[1]–[10]`) | **Bib Typo:** PDF author is **`R. Chouhan`** (Ruchika Chouhan), NOT `I. Chouhan`! (ICSCSA 2024, pp. 7–14, `10.1109/ICSCSA64454.2024.00009`) | **Fix `I. Chouhan` → `R. Chouhan`**; cite `[6]` individually as survey paper |
| **[7]** | O. Senevirathna *et al.*, 2024 | Sec. 2.2 (and in `[1]–[10]`) | **Minor Spelling:** PDF 3rd author prints `Thusithanjana Thilakarthna` (`T. Thilakarthna`), Bib wrote `T. Thilakarathna` (ICAC 2024, pp. 360–365) | Fix spelling `T. Thilakarthna` |
| **[8]** | M. Hansanie & T. Silva, 2024 | **NO** (only inside `[1]–[10]`) | Matches ICIPRoB 2024 (`10.1109/ICIPRoB62548.2024.10543444`) | **Add individual citation `[8]`** in Sec. I / 2.2 |
| **[9]** | **S. Nikam** *et al.*, 2025 | **NO** (only inside `[1]–[10]`) | **Bib Typo:** PDF 1st author is **`S. Nikam`** (Swati Nikam — no `Y.` initial!) (ICCUBEA 2025, `10.1109/ICCUBEA65967.2025.11284176`) | **Fix `S. Y. Nikam` → `S. Nikam`**; **add individual citation `[9]`** |
| **[10]** | S. Shinde *et al.*, 2026 | Sec. 2.2 (and in `[1]–[10]`) | Matches IRJAEH 2026 (`10.47392/IRJAEH.2026.0547`) | Keep individual citation `[10]` |
| **[11]** | Y.-J. Lee & C.-A. Lee, 2025 | Sec. 2.2 | Matches *Sensors and Materials* 2025 (`vol. 37, no. 8, pp. 3773–3784, 2025`, `10.18494/SAM5556`) | Clean (ensure `2025` is preserved) |
| **[12]** | J. Liu & J. Shen, 2026 | Sec. 1.2, Sec. 2.4 | Matches *Data and Metadata* 2026 (`10.56294/dm20261403`) | Clean |
| **[13]** | A. Khadeer & S. Tabassum, 2026 | Sec. 1.2 (misattributed) | Matches IJESR 2026 (`vol. 16, no. 3, pp. 128–136`) | Fix Sec. 1.2 attribution (rule-based + SkinSAFE + 7-day feedback) & cite in Sec. II |
| **[14]** | M. Furqan *et al.*, 2026 | Sec. 1.3, Sec. 2.5 | Matches *IEEE Access* 2026 (`vol. 14, pp. 117124–117136`, `10.1109/ACCESS.2026.3717721`) | Clean |
| **[15]** | M. M. Shahriar *et al.*, 2026 | **NEVER CITED ANYWHERE!** | Matches `arXiv:2609.29341` (*SkinAgent AI*, Sep. 2026) | **Add explicit citation `[15]`** in Sec. I / 2.5 |

---

## 2. Verified Literature Comparison Matrix (`[1]–[15]` vs REL-CAS)

| Ref | System / Study | Modality & Core Technique | Context / Env | Feedback / Longitudinal | Reliability Score (`R`) & Contradiction Check | Attenuated Score Update `A(R)` |
|---|---|---|---|---|---|---|
| **[1]** | Sindhu *et al.* (2025) | CNN (skin type) + YOLOv8 (acne) + TF-IDF cosine (`1,224` products) | No | Static snapshot | No | No |
| **[2]** | Vinutha *et al.* (2024) | Ingredient one-hot + t-SNE / Bokeh (`1,472` Sephora products) | No | Static snapshot | No | No |
| **[3]** | Nirupama & Hegde (2026) | CNN + LSTM/BERT NLP + UBCF/IBCF + allergy filter | Review sentiment | Static CF + NLP | No | No |
| **[4]** | Samarakoon *et al.* (2023) | CNN (acne/skin/spots) + K-means popularity + post-care CNN allergy/RNN sentiment | Post-care check | Reactive alert/post-care | No | No |
| **[5]** | Perumal *et al.* (2025) | CNN + OpenCV (acne/oil/UV) + KNN + NLP 7-day regimen | Brightness UV | Adaptive via feedback/KNN | No | No |
| **[6]** | Chouhan & Barde (2024) | Survey of DL/ML cosmetic recommenders & datasets | N/A (Survey) | N/A | N/A | N/A |
| **[7]** | Senevirathna *et al.* (2024) | Custom CNN + XGBoost + SVM + cheek RGB + hybrid CBF/CF MLP | No | Rating feedback | No | No |
| **[8]** | Hansanie & Silva (2024) | Keras CNN (ACNE04+DermNet) + Protégé OWL ontology similarity | Allergies/profile | User rating update | No | No |
| **[9]** | Nikam *et al.* (2025) | EfficientNet-B0 + HSV/RGB K-means + age/gender + cosine TF-IDF (`1,700` products) | Demographics | Static snapshot | No | No |
| **[10]** | Shinde *et al.* (2026) | *Beauty-Skin AI*: PyTorch CNN + OpenCV + rule AM/PM + IndexedDB history | Multi-source image | Local history comparison | Heuristic confidence only | No |
| **[11]** | Lee & Lee (2025) | Mobile Android + FRM + 3×3 matrix + GPS/weather API + crowd ratings (`54` users) | Temp, humidity, UV | Unweighted linear blend (`w1..w5`) | No contradiction or channel-quality gate | No |
| **[12]** | Liu & Shen (2026) | *MAFAR*: multisource adaptive fusion + attention + NLP + RL (`Kaggle INCI`) | Temp, humidity, pollution, lifestyle | Continuous RL updates | No deterministic piecewise gate | No |
| **[13]** | Khadeer & Tabassum (2026) | *DermalSense AI*: rule-based heuristics + SkinSAFE (`50k+`) + 7-day feedback | No | 7-day binary/safety refinement | No numeric `R` or contradiction penalty | No |
| **[14]** | Furqan *et al.* (2026) | *RG-MF*: ViT + soft-label metadata + learned `r in [0,1]` gate before fusion (HAM10000) | Clinical metadata | Single lesion diagnosis | Yes (metadata availability/plausibility gate) | Continuous metadata gate (not longitudinal ranking) |
| **[15]** | Shahriar *et al.* (2026) | *SkinAgent AI*: EfficientNetV2 + CIOS + bounded LLM tools & safety/privacy guards | Session context | Explicitly unmeasured (p. 16) | Tool/input quality PASS/WARN/FAIL gate | No longitudinal score-update control |
| **Ours** | **REL-CAS** | **5-channel normalized evidence + quantitative contradiction `Phi_c` + 4-state `A(R)`** | **Physical env (`Ec..Ef`)** | **Longitudinal `S_final` clamped `[5,100]`** | **Yes (`R` + quantitative contradiction penalty)** | **Yes (`{1.00, 0.50, 0.20, 0.00}`)** |

---

## 3. Ready-to-Use Individual Citations (Reference Text Preview for Step 12)

*(Preserves original 6-page layout budget while eliminating range brackets `[1]–[10]`, fixing `[5], [6], [7], [9]`, and citing every reference `[1]–[15]` individually and accurately.)*

- **Sec. I:** Replace `[1]–[10]` with: `"...using facial analysis [1], [4], [5], [7], [8], [9], [10], ingredient profiles [2], multimodal NLP and collaborative filtering [3], and mobile context [11], as summarized in recent reviews [6]."`
- **Sec. 1.1:** Replace `[1]-[10]` with individual mentions: `"...facial image classification [1], [7], [8], [9], [10], ingredient-based matching [2], [13], and post-recommendation or survey synthesis [3], [4], [5], [6]."`
- **Sec. 1.2:** Replace `[12], [13]` with: `"...multisource attention and reinforcement learning [12], multimodal CNN–NLP collaborative filtering [3], rule-based SkinSAFE filtering with seven-day feedback [13], and safety-grounded LLM agent orchestration [15], ..."`
- **Sec. 2.2:** Expand to cite `[1], [4], [5], [7], [8], [9], [10], [11]` individually (noting ontology integration `[8]` and demographic/TF-IDF filtering `[9]`).
- **Sec. 2.3 / 2.4 / 2.5:** Cite `[3]` and `[12]` under learning/multisource pipelines, `[13]` for 7-day rule refinement, `[14]` for teledermatology metadata reliability gating, and `[15]` for bounded non-diagnostic agentic orchestration (which notes that longitudinal skin outcomes remain unmeasured).
- **References corrections in Step 12:**
  - `[5]` `I. Perumal, P. Kalaivani, A. Naveenkumar, V. Saran, K. Sriram, and N. Suruthi, “AI-Driven Personalized Skincare Recommendations,” in 2025 International Conference on Electronics and Renewable Systems (ICEARS), 2025, pp. 1086–1091, doi: 10.1109/ICEARS64219.2025.10940359.`
  - `[6]` `R. Chouhan and S. Barde, “A Review on Cosmetic Product Recommendation Using Deep Learning,” in 2024 4th International Conference on Soft Computing for Security Applications (ICSCSA), 2024, pp. 7–14, doi: 10.1109/ICSCSA64454.2024.00009.`
  - `[7]` Fix `T. Thilakarathna` → `T. Thilakarthna` (and optionally `pp. 360–365`).
  - `[9]` Fix `S. Y. Nikam` → `S. Nikam`.
