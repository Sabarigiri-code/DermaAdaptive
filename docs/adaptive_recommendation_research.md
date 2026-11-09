# Reliability-Gated Longitudinal Adaptive Recommendation Algorithm (RLAR)
**Technical Specification & Research Contribution Document**
*Prepared for Final Year Project (FYP) & IEEE Manuscript Integration*

---

## 1. Problem Addressed
Conventional automated cosmetic skincare recommenders operate under static single-point assumptions: they take a user's self-reported skin profile or a single snapshot image and output a fixed product routine. In reality:
1. **Dynamic Skin State**: Human skin evolves continuously in response to active treatments, seasonal climate shifts, barrier degradation, and product tolerability.
2. **Fragile Sensor/Image Quality**: Single smartphone facial captures suffer from variable lighting, angle distortions, and blur, making naive dynamic updates prone to severe recommendation oscillation.
3. **Noisy/Incomplete Evidence**: Real-world users frequently skip daily logs, lack localized UV/weather telemetry, or submit inconsistent feedback.
4. **Dangerous Over-Adaptation**: Changing a skincare regimen aggressively based on weak, noisy, or conflicting signals risks compromising the skin barrier (e.g., escalating active acids when redness was caused by temporary environmental windburn rather than persistent acne).

**The Solution**: The **Reliability-Gated Longitudinal Adaptive Recommendation Algorithm (RLAR)** introduces an explicit multi-modal evidence fusion engine coupled with a deterministic **Reliability Gate**. Dynamic adaptation is modulated strictly as a function of multi-modal evidence reliability ($R \in [0.0, 1.0]$). When evidence is sparse or contradictory, the algorithm enforces conservative guardrails or retains verified prior regimens.

---

## 2. Input Features & Multi-Modal Modalities
The algorithm ingests 5 heterogeneous, multi-modal evidence channels:

| Channel | Source Modality | Key Ingested Metrics | Metric Range |
| :--- | :--- | :--- | :--- |
| **Current State** ($E_{\text{current}}$) | Computer Vision Facial Analysis | Image quality score (Laplacian blur variance + illumination check), detected skin type, mean feature extraction confidence across redness, oiliness, hydration, and texture proxies. | Quality $\in [0, 100]$, Confidence $\in [0.0, 1.0]$ |
| **Historical State** ($E_{\text{history}}$) | Longitudinal Database Records | Sequential chronological analyses ($N$), baseline reference analysis, feature deltas ($\Delta = \text{current} - \text{baseline}$). | $N \ge 0$, $\Delta \in [-1.0, 1.0]$ |
| **Environment** ($E_{\text{env}}$) | Real-time Open-Meteo Weather/AQI Telemetry | Ambient temperature ($^\circ\text{C}$), relative humidity ($\%RH$), solar UV index, and particulate Air Quality Index (AQI) based on user coordinates. | Temp $\in [-20, 50]$, RH $\in [0, 100]$, UV $\in [0, 15]$ |
| **Usage / Adherence** ($E_{\text{usage}}$) | User Application Logs | Verified routine applications logged within a 30-day temporal window ($L$). | $L \ge 0$ |
| **Experiential Feedback** ($E_{\text{feedback}}$) | User Formulation Reports | Product star ratings (1–5), observed cosmetic outcomes, and critically: **adverse reaction / breakout flags** (`caused_breakout`). | Rating $\in [1, 5]$, Breakout $\in \{0, 1\}$ |

---

## 3. Evidence Reliability Formulation
The composite Evidence Reliability Score $R \in [0.0, 1.0]$ is computed through a linear combination of normalized evidence components $E_i \in [0.0, 1.0]$:

$$R = \left( w_{\text{current}} E_{\text{current}} + w_{\text{history}} E_{\text{history}} + w_{\text{env}} E_{\text{env}} + w_{\text{usage}} E_{\text{usage}} + w_{\text{feedback}} E_{\text{feedback}} \right) \times \Phi_{\text{consistency}}$$

### Evidence Normalization Definitions:
1. **$E_{\text{current}}$**:
   $$E_{\text{current}} = 0.5 \cdot \min\left(1.0, \frac{\text{Quality}}{100}\right) + 0.5 \cdot \bar{C}_{\text{features}}$$
   *(If only self-reported questionnaire exists without image analysis, $E_{\text{current}} = 0.35$)*.

2. **$E_{\text{history}}$**:
   $$E_{\text{history}} = \begin{cases} 
   0.00 & N = 0 \\ 
   0.35 & N = 1 \text{ (Baseline established)} \\ 
   0.70 & N = 2 \text{ (Initial 2-point delta)} \\ 
   1.00 & N \ge 3 \text{ (Multi-point longitudinal trajectory)} 
   \end{cases}$$

3. **$E_{\text{env}}$**:
   $$E_{\text{env}} = \begin{cases} 
   1.00 & \text{Real Temp, Humidity, UV, and AQI present} \\ 
   0.85 & \text{Real Temp, Humidity, and UV present} \\ 
   0.00 & \text{Telemetry unavailable (No synthetic fabrication)} 
   \end{cases}$$

4. **$E_{\text{usage}}$**:
   $$E_{\text{usage}} = \begin{cases} 
   1.00 & L \ge 14 \text{ logs in 30 days} \\ 
   0.75 & 7 \le L < 14 \\ 
   0.50 & 3 \le L < 7 \\ 
   0.25 & 1 \le L < 3 \\ 
   0.00 & L = 0 
   \end{cases}$$

5. **$E_{\text{feedback}}$**:
   $$E_{\text{feedback}} = \begin{cases} 
   1.00 & F \ge 5 \text{ feedback submissions} \\ 
   0.75 & 3 \le F < 5 \\ 
   0.50 & 1 \le F < 3 \\ 
   0.00 & F = 0 
   \end{cases}$$

6. **Inconsistency Penalty ($\Phi_{\text{consistency}}$)**:
   If computer vision metrics indicate a positive progress trajectory (`status = "improved"`), but recent user feedback explicitly reports adverse breakouts or severe irritation (`caused_breakout = True`), a contradiction factor is triggered:
   $$\Phi_{\text{consistency}} = 0.70 \quad (\text{otherwise } 1.00)$$

---

## 4. Longitudinal Change & Trajectory Calculation
Longitudinal trend is determined across valid chronological observations:
$$\Delta_{\text{feature}} = \text{Value}_{\text{current}} - \text{Value}_{\text{baseline}}$$

Features are evaluated with domain-specific directionality:
- **Hydration Proxy**: Increase indicates favorable barrier recovery ($\Delta > 0.02$).
- **Redness / Oiliness / Texture Roughness**: Decrease indicates favorable improvement ($\Delta < -0.02$).
- **Classification Output**:
  - `IMPROVING`: Positive deltas exceed negative deltas.
  - `DECLINING`: Degradation or irritation markers increasing.
  - `STABLE`: All feature shifts within boundary tolerance ($|\Delta| \le 0.02$).
  - `INSUFFICIENT_DATA`: Less than 2 valid historical analyses.

---

## 5. Reliability Gate & Adaptive Weighting
The Reliability Gate maps the continuous score $R$ into discrete, deterministic adaptation boundaries:

| Reliability Score $R$ | Classification | Gate State ($\mathcal{G}$) | Adaptive Weight ($\omega$) | Algorithmic Action |
| :---: | :---: | :---: | :---: | :--- |
| **$R \ge 0.75$** | **HIGH** | `STRONG_ADAPTATION` | $\omega = 1.00$ | Full dynamic weight adjustments to product scoring based on longitudinal shifts, weather extremes, and feedback. |
| **$0.50 \le R < 0.75$** | **MEDIUM** | `MODERATE_ADAPTATION` | $\omega = 0.50$ | Half-strength modulation. Dynamic adjustments are bounded to prevent destabilizing current skin barrier homeostasis. |
| **$0.30 \le R < 0.50$** | **LOW** | `CONSERVATIVE_ADAPTATION` | $\omega = 0.20$ | Minimal modulation. Fallback to baseline dermatological suitability rules with cautionary flags. |
| **$R < 0.30$** | **INSUFFICIENT** | `RETAIN_PREVIOUS` / `INSUFFICIENT_EVIDENCE` | $\omega = 0.00$ | **Zero dynamic alterations**. If previous verified recommendation exists, retain it intact; otherwise provide standard gentle baseline essentials. |

---

## 6. Dynamic Formulation Scoring Modulations
For each candidate formulation $P$, its base cosmetic compatibility score $S_{\text{base}}(P)$ is modified by the reliability-gated term:

$$S_{\text{final}}(P) = S_{\text{base}}(P) + \omega \cdot \left[ \delta_{\text{trajectory}}(P) + \delta_{\text{weather}}(P) + \delta_{\text{feedback}}(P) \right]$$

### Modulations Applied:
- **Longitudinal Trend Shifts**:
  - When skin is `DECLINING`: Soothing barrier-repair formulations (Ceramides, Centella Asiatica, Panthenol) receive $+25.0 \cdot \omega$ points. Strong chemical exfoliants (Glycolic, Salicylic, scrubs) are de-escalated by $-20.0 \cdot \omega$ points.
  - When skin is `IMPROVING`: Maintenance actives and antioxidants receive $+15.0 \cdot \omega$ points.
- **Environmental Context Modulations**:
  - Solar UV Index $\ge 6.0$: Broad-spectrum SPF formulations receive $+20.0 \cdot \omega$ photoprotective boost.
  - High Relative Humidity ($> 75\%$): Lightweight water-gel emulsions receive $+12.0 \cdot \omega$; heavy occlusive balms penalized $-12.0 \cdot \omega$.
  - Low Humidity ($< 35\%$): Barrier-fortifying humectants and ceramides boosted $+15.0 \cdot \omega$.
- **Hard Safety Exclusions**:
  - Any product containing a user-restricted allergen: **Immediate Exclusion** ($S = 0.00$).
  - Any product flagged by the user as `caused_breakout = True`: **Immediate Exclusion** ($S = 0.00$).

---

## 7. Algorithm Pseudocode

```text
ALGORITHM: ReliabilityGatedAdaptiveRecommendation(User, DB)
INPUT: Authenticated User ID, Database Session
OUTPUT: AdaptiveRecommendationResult (Regimen, Reliability, Gate, Reasoning)

1. CurrentAnalysis ← Query latest SkinAnalysis(User)
2. EnvContext ← Query latest EnvironmentContext(User)
3. PreviousRec ← Query latest Recommendation(User)

4. // Step 1: Extract 5-channel normalized evidence
   E_current ← ExtractCVQualityAndConfidence(CurrentAnalysis)
   E_history ← ExtractLongitudinalDepth(User)
   E_env ← ExtractRealWeatherTelemetry(EnvContext)
   E_usage ← ExtractAdherenceLogs(User, Window=30 days)
   E_feedback ← ExtractUserFeedback(User)

5. // Step 2: Detect contradiction & calculate Reliability
   IsContradictory ← CheckDivergence(CurrentAnalysis, Feedback)
   R_raw ← (0.30*E_current + 0.25*E_history + 0.15*E_env + 0.15*E_usage + 0.15*E_feedback)
   IF IsContradictory THEN R ← R_raw * 0.70 ELSE R ← R_raw

6. // Step 3: Classify Longitudinal Trend
   (Trend, Deltas) ← EvaluateTrajectory(User)

7. // Step 4: Reliability Gating
   IF R >= 0.75 THEN
       Gate ← "STRONG_ADAPTATION", Weight ← 1.00
   ELSE IF R >= 0.50 THEN
       Gate ← "MODERATE_ADAPTATION", Weight ← 0.50
   ELSE IF R >= 0.30 THEN
       Gate ← "CONSERVATIVE_ADAPTATION", Weight ← 0.20
   ELSE
       IF PreviousRec exists THEN
           RETURN RetainRegimen(PreviousRec, Gate="RETAIN_PREVIOUS", R)
       ELSE
           Gate ← "INSUFFICIENT_EVIDENCE", Weight ← 0.00

8. // Step 5: Score Formulations with Reliability Modifiers
   FOR EACH Product in ActiveCatalog DO
       IF Product has RestrictedIngredient OR CausedBreakout THEN
           Exclude(Product)
           CONTINUE
       BaseScore ← ComputeBaselineMatch(Product, SkinType, Concerns, Budget)
       DeltaScore ← Weight * (TrajectoryMod(Trend) + WeatherMod(EnvContext))
       FinalScore ← Clamp(BaseScore + DeltaScore, 5.0, 100.0)
   
9. Regimen ← AssembleRoutine(RankedProducts, AM_PM_Structure)
10. Persist Recommendation(User, RoutineType="ADAPTIVE", Status="ACTIVE")
11. RETURN AdaptiveRecommendationResult(Regimen, R, Gate, Trend, Explanation)
```

---

## 8. Configurable Parameters & Hyperparameters

```python
# Evidence Fusion Weights
WEIGHT_CURRENT_EVIDENCE = 0.30
WEIGHT_HISTORY_EVIDENCE = 0.25
WEIGHT_ENV_EVIDENCE = 0.15
WEIGHT_USAGE_EVIDENCE = 0.15
WEIGHT_FEEDBACK_EVIDENCE = 0.15

# Gating Thresholds
HIGH_RELIABILITY_THRESHOLD = 0.75
MEDIUM_RELIABILITY_THRESHOLD = 0.50
MINIMUM_RELIABILITY_THRESHOLD = 0.30

# Penalties
INCONSISTENCY_PENALTY = 0.70
```

---

## 9. Research Integrity & Known Limitations
1. **No Medical Diagnostic Claim**: The system measures cosmetic proxy parameters (hue redness, specular reflection oiliness, texture roughness) derived via classical OpenCV heuristics; it explicitly does not deliver clinical dermatology diagnoses.
2. **Evaluated Controlled Testbench**: Performance is evaluated via deterministic test suites (`tests/test_adaptive_recommendation.py`) and simulated multi-modal scenarios. Claims of clinical efficacy or medical accuracy are strictly avoided until multi-center clinical trials are conducted.
3. **Network Telemetry Dependency**: When external environmental APIs (Open-Meteo) are unreachable, the system gracefully reduces $E_{\text{env}} = 0.00$ without fabricating artificial weather parameters.
