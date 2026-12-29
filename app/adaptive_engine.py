"""
Reliability-Gated Longitudinal Adaptive Recommendation Algorithm
Main Research Module for Context-Aware Personalized Skincare.

Core Concept:
A recommendation should become dynamically adaptive ONLY when the available
multi-modal evidence (current computer vision, longitudinal trajectories,
real-time environment, usage adherence, and user feedback) is sufficiently reliable.
When evidence is incomplete, noisy, or contradictory, the algorithm gates
adaptation, enforcing conservative boundaries or retaining previous reliable regimens.
"""

import json
import math
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session
from app.models import (
    as_utc,
    User,
    UserProfile,
    SkinProfile,
    SkinAnalysis,
    SkinFeature,
    EnvironmentContext,
    UsageLog,
    Feedback,
    ProgressRecord,
    Recommendation,
    RecommendationItem,
    Product,
    ProductCategory,
    ProductIngredient,
    IngredientRestriction,
)
from app.schemas import (
    ProductDto,
    RecommendationItemDto,
    RoutineRecommendationDto,
    RecommendationResponseDto,
    AdaptiveEvidenceBreakdownDto,
    AdaptiveRecommendationResultDto,
)
from app.longitudinal import evaluate_feature_comparison, get_user_progress_summary
from app.recommendation import (
    SCORE_EXACT_SKIN_MATCH,
    SCORE_UNIVERSAL_SKIN_MATCH,
    SCORE_CONCERN_MATCH,
    SCORE_LOW_COMEDOGENIC,
    SCORE_LOW_IRRITANCY,
    PENALTY_HIGH_COMEDOGENIC,
    SCORE_BUDGET_MATCH,
    matches_budget,
    _build_product_dto,
    _build_routine_group,
)


# ==============================================================================
# CONFIGURABLE RESEARCH HYPERPARAMETERS & WEIGHT CONSTANTS
# ==============================================================================
# Evidence Reliability Weights (Normalized: sum = 1.00)
WEIGHT_CURRENT_EVIDENCE = 0.30    # Computer vision analysis quality & feature confidence
WEIGHT_HISTORY_EVIDENCE = 0.25    # Longitudinal observation depth & trajectory stability
WEIGHT_ENV_EVIDENCE = 0.15        # Real-time ambient environmental context availability
WEIGHT_USAGE_EVIDENCE = 0.15      # Confirmed user routine application adherence
WEIGHT_FEEDBACK_EVIDENCE = 0.15   # Experiential feedback & tolerability reports

# Reliability Gating Thresholds (Experimental Algorithm Parameters)
HIGH_RELIABILITY_THRESHOLD = 0.75      # Full dynamic adaptation permitted
MEDIUM_RELIABILITY_THRESHOLD = 0.50    # Moderate, half-weighted adaptation permitted
MINIMUM_RELIABILITY_THRESHOLD = 0.30   # Conservative adaptation only (< 0.30 -> retain previous)

# Consistency Penalty Factor (Applied when CV evidence and user feedback conflict)
INCONSISTENCY_PENALTY = 0.70
MAX_CONTRADICTION_PENALTY = 0.30  # Max penalty delta (Phi_c ranges in [0.70, 1.00])


# ==============================================================================
# 1. EVIDENCE EXTRACTION & NORMALIZATION
# ==============================================================================
def _is_finite(val: Any) -> bool:
    """Returns True if val can be converted to a finite float."""
    if val is None or isinstance(val, bool):
        return False
    try:
        return math.isfinite(float(val))
    except (TypeError, ValueError):
        return False


def _clamp01(val: Any, default: float = 0.0) -> float:
    """Clamps a numeric value into [0.0, 1.0], returning default if invalid/NaN/Inf."""
    if not _is_finite(val):
        return default
    return min(max(float(val), 0.0), 1.0)


def extract_evidence_components(
    db: Session,
    user: User,
    current_analysis: Optional[SkinAnalysis],
    env_context: Optional[EnvironmentContext],
    recent_days: int = 30
) -> Tuple[Dict[str, float], Dict[str, Any], bool]:
    """
    Extracts multi-modal evidence across 5 dimensions and computes normalized
    scores E_i in [0.0, 1.0]. Also identifies potential evidence contradictions.
    """
    # ---------------------------------------------------------
    # 1. Current State Evidence (E_current)
    # ---------------------------------------------------------
    if current_analysis:
        raw_quality = float(current_analysis.quality_score) if _is_finite(current_analysis.quality_score) else 0.0
        norm_quality = _clamp01(raw_quality / 100.0, default=0.0)

        feature_confs = [
            _clamp01(f.confidence)
            for f in (current_analysis.features or [])
            if _is_finite(f.confidence)
        ]
        mean_conf = sum(feature_confs) / len(feature_confs) if feature_confs else 0.35
        e_current = round(_clamp01(0.5 * norm_quality + 0.5 * mean_conf, default=0.35), 4)
    else:
        # User only has self-reported questionnaire profile
        e_current = 0.35

    # ---------------------------------------------------------
    # 2. Longitudinal History Evidence (E_history)
    # ---------------------------------------------------------
    all_analyses = (
        db.query(SkinAnalysis)
        .filter(SkinAnalysis.user_id == user.id)
        .order_by(SkinAnalysis.created_at.asc())
        .all()
    )
    analysis_count = len(all_analyses)

    if analysis_count == 0:
        e_history = 0.0
    elif analysis_count == 1:
        e_history = 0.35  # Baseline established, longitudinal trend nascent
    elif analysis_count == 2:
        e_history = 0.70  # Initial 2-point delta available
    else:
        e_history = 1.00  # Multi-point longitudinal trajectory established

    # ---------------------------------------------------------
    # 3. Environmental Context Evidence (E_env)
    # ---------------------------------------------------------
    # Must use REAL stored, physically valid environment context. No fabrication.
    temp_ok = env_context is not None and _is_finite(env_context.temperature) and (-60.0 <= float(env_context.temperature) <= 65.0)
    humid_ok = env_context is not None and _is_finite(env_context.humidity) and (0.0 <= float(env_context.humidity) <= 100.0)
    if temp_ok and humid_ok:
        has_uv = _is_finite(env_context.uv_index) and (0.0 <= float(env_context.uv_index) <= 20.0)
        has_aqi = _is_finite(env_context.air_quality_index) and (0.0 <= float(env_context.air_quality_index) <= 1000.0)
        if has_uv and has_aqi:
            e_env = 1.00
        elif has_uv or has_aqi:
            e_env = 0.85
        else:
            e_env = 0.70
    else:
        e_env = 0.00  # Missing or invalid environment context

    # ---------------------------------------------------------
    # 4. Usage / Adherence Evidence (E_usage)
    # ---------------------------------------------------------
    valid_days = max(1, int(recent_days)) if _is_finite(recent_days) else 30
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=valid_days)
    usage_logs = (
        db.query(UsageLog)
        .filter(UsageLog.user_id == user.id, UsageLog.created_at >= cutoff_date)
        .all()
    )
    log_count = len(usage_logs)

    if log_count >= 14:
        e_usage = 1.00
    elif log_count >= 7:
        e_usage = 0.75
    elif log_count >= 3:
        e_usage = 0.50
    elif log_count >= 1:
        e_usage = 0.25
    else:
        e_usage = 0.00

    # ---------------------------------------------------------
    # 5. Feedback Evidence (E_feedback)
    # ---------------------------------------------------------
    feedbacks = (
        db.query(Feedback)
        .filter(Feedback.user_id == user.id)
        .all()
    )
    fb_count = len(feedbacks)

    if fb_count >= 5:
        e_feedback = 1.00
    elif fb_count >= 3:
        e_feedback = 0.75
    elif fb_count >= 1:
        e_feedback = 0.50
    else:
        e_feedback = 0.00

    # ---------------------------------------------------------
    # Consistency Check (Quantitative Contradiction Detection)
    # ---------------------------------------------------------
    is_contradictory = False
    contradiction_score = 0.0  # Normalized contradiction in [0.0, 1.0]

    if analysis_count >= 2 and fb_count >= 1:
        recent_prog = (
            db.query(ProgressRecord)
            .filter(ProgressRecord.user_id == user.id)
            .order_by(ProgressRecord.recorded_at.desc())
            .first()
        )
        latest_feedbacks = (
            db.query(Feedback)
            .filter(Feedback.user_id == user.id)
            .order_by(Feedback.feedback_date.desc(), Feedback.id.desc())
            .limit(3)
            .all()
        )
        recent_breakout = any(f.caused_breakout for f in latest_feedbacks)
        
        # Case A: Objective improvement vs Subjective adverse event (breakout)
        if recent_prog and recent_prog.overall_progress_status == "improved" and recent_breakout:
            breakout_count = sum(1 for f in latest_feedbacks if f.caused_breakout)
            contradiction_score = round(min(1.0, breakout_count / len(latest_feedbacks)), 4)
            is_contradictory = True
        # Case B: Objective decline/needs_adjustment vs Subjective high satisfaction
        elif recent_prog and recent_prog.overall_progress_status == "needs_adjustment" and latest_feedbacks:
            avg_rating = sum(f.rating for f in latest_feedbacks) / len(latest_feedbacks)
            if avg_rating > 3.0:
                # Continuous mapping: 3.0 -> 0.0 contradiction, >= 4.8 -> 1.0 contradiction
                contradiction_score = round(min(1.0, max(0.0, (avg_rating - 3.0) / (4.8 - 3.0))), 4)
                if avg_rating >= 4.8 or contradiction_score >= 0.8:
                    is_contradictory = True

    evidence_dict = {
        "current_evidence": e_current,
        "history_evidence": e_history,
        "env_evidence": e_env,
        "usage_evidence": e_usage,
        "feedback_evidence": e_feedback,
    }

    meta = {
        "analysis_count": analysis_count,
        "usage_log_count": log_count,
        "feedback_count": fb_count,
        "has_real_environment": e_env > 0.0,
        "is_contradictory": is_contradictory,
        "contradiction_score": contradiction_score,
    }

    return evidence_dict, meta, is_contradictory


# ==============================================================================
# 2. EVIDENCE RELIABILITY CALCULATION
# ==============================================================================
def compute_consistency_factor(contradiction_score_or_flag: Any) -> float:
    """
    Computes quantitative consistency factor Phi_c in [0.70, 1.00].
    Phi_c = 1.00 - MAX_CONTRADICTION_PENALTY * C_score
    - If C_score == 0.0 (fully consistent): Phi_c = 1.00
    - If C_score == 1.0 (material contradiction): Phi_c = 0.70
    - If C_score in (0.0, 1.0): smoothly scales between 0.70 and 1.00
    """
    if isinstance(contradiction_score_or_flag, bool):
        c_val = 1.0 if contradiction_score_or_flag else 0.0
    elif isinstance(contradiction_score_or_flag, (int, float)):
        c_val = min(max(float(contradiction_score_or_flag), 0.0), 1.0)
    else:
        c_val = 0.0
    return round(1.00 - MAX_CONTRADICTION_PENALTY * c_val, 4)


def calculate_reliability_score(
    evidence: Dict[str, float],
    is_contradictory: Any = False
) -> Tuple[float, str]:
    """
    Computes overall reliability R using the weighted linear evidence model:
    R = (w_curr*E_curr + w_hist*E_hist + w_env*E_env + w_use*E_use + w_fb*E_fb) * Phi_c

    Phi_c is quantitatively derived from the contradiction score.
    Returns (reliability_score, reliability_level).
    """
    raw_r = (
        WEIGHT_CURRENT_EVIDENCE * _clamp01(evidence.get("current_evidence")) +
        WEIGHT_HISTORY_EVIDENCE * _clamp01(evidence.get("history_evidence")) +
        WEIGHT_ENV_EVIDENCE * _clamp01(evidence.get("env_evidence")) +
        WEIGHT_USAGE_EVIDENCE * _clamp01(evidence.get("usage_evidence")) +
        WEIGHT_FEEDBACK_EVIDENCE * _clamp01(evidence.get("feedback_evidence"))
    )

    phi_c = compute_consistency_factor(is_contradictory)
    raw_r *= phi_c

    final_score = round(min(max(raw_r, 0.0), 1.0), 4)

    if final_score >= HIGH_RELIABILITY_THRESHOLD:
        level = "HIGH"
    elif final_score >= MEDIUM_RELIABILITY_THRESHOLD:
        level = "MEDIUM"
    elif final_score >= MINIMUM_RELIABILITY_THRESHOLD:
        level = "LOW"
    else:
        level = "INSUFFICIENT"

    return final_score, level


# ==============================================================================
# 3. LONGITUDINAL CHANGE & TREND DETECTION
# ==============================================================================
def detect_longitudinal_trend(
    db: Session,
    user_id: int
) -> Tuple[str, Dict[str, float]]:
    """
    Evaluates chronological trajectory across available analyses.
    Returns trend ("IMPROVING", "STABLE", "DECLINING", "INSUFFICIENT_DATA")
    and individual feature delta summary.
    """
    summary = get_user_progress_summary(db, user_id)
    if not summary.get("has_data") or summary.get("analysis_count", 0) < 2:
        return "INSUFFICIENT_DATA", {}

    deltas_list = summary.get("deltas", [])
    delta_map = {d["feature_name"]: float(d["delta"]) for d in deltas_list}

    overall_status = summary.get("overall_status", "maintained")
    if overall_status == "improved":
        trend = "IMPROVING"
    elif overall_status == "needs_adjustment":
        trend = "DECLINING"
    elif overall_status == "maintained":
        trend = "STABLE"
    else:
        trend = "INSUFFICIENT_DATA"

    return trend, delta_map


# ==============================================================================
# 4. RELIABILITY GATE & ADAPTIVE WEIGHT DETERMINATION
# ==============================================================================
def evaluate_reliability_gate(
    reliability_score: float,
    trend: str,
    has_previous_rec: bool
) -> Tuple[str, float, str]:
    """
    Enforces the explicit reliability gate to determine the adaptation level:
    - STRONG_ADAPTATION (weight 1.0)
    - MODERATE_ADAPTATION (weight 0.5)
    - CONSERVATIVE_ADAPTATION (weight 0.2)
    - RETAIN_PREVIOUS (weight 0.0) when evidence is insufficient and previous exists
    - INSUFFICIENT_EVIDENCE (weight 0.0) when no prior exists
    """
    if reliability_score >= HIGH_RELIABILITY_THRESHOLD:
        return (
            "STRONG_ADAPTATION",
            1.00,
            "High multi-modal evidence reliability. Full dynamic routine adaptation permitted."
        )
    elif reliability_score >= MEDIUM_RELIABILITY_THRESHOLD:
        return (
            "MODERATE_ADAPTATION",
            0.50,
            "Moderate evidence reliability. Regimen adapted with bounded half-weight adjustments to maintain stability."
        )
    elif reliability_score >= MINIMUM_RELIABILITY_THRESHOLD:
        return (
            "CONSERVATIVE_ADAPTATION",
            0.20,
            "Low evidence reliability. Regimen generated conservatively using baseline safety constraints with minimal dynamic shift."
        )
    else:
        if has_previous_rec:
            return (
                "RETAIN_PREVIOUS",
                0.00,
                "Insufficient evidence reliability (< 0.30). Preserving previous verified recommendation to avoid ungrounded routine alterations."
            )
        else:
            return (
                "INSUFFICIENT_EVIDENCE",
                0.00,
                "Insufficient multi-modal evidence (< 0.30) and no prior history. Recommending gentle baseline essentials."
            )


# ==============================================================================
# 5. DYNAMIC FORMULATION SCORING & ADAPTIVE ROUTINE GENERATION
# ==============================================================================
def score_product_adaptively(
    product: Product,
    user_skin_type: str,
    user_concerns: List[str],
    user_budget: str,
    user_restricted_ids: set,
    trend: str,
    delta_map: Dict[str, float],
    env_context: Optional[EnvironmentContext],
    adherence_penalty_product_ids: set,
    breakout_product_ids: set,
    adaptive_weight: float
) -> Tuple[Decimal, Decimal, Decimal, str, str, str]:
    """
    Calculates explainable product score strictly following the research formula:
    Delta(p) = S_new(p) - S_base(p)  (unweighted sum of dynamic context modifiers)
    S_final(p) = S_base(p) + A(R) * Delta(p)
    """
    # Hard exclusion check: Restricted ingredients or confirmed breakout product
    for pi in product.product_ingredients:
        if pi.ingredient_id in user_restricted_ids:
            return Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), "EXCLUDED", "Contains user restricted ingredient", "Restricted"

    if product.id in breakout_product_ids:
        return Decimal("0.00"), Decimal("0.00"), Decimal("0.00"), "EXCLUDED", "Excluded due to user-reported irritation or breakout", "Adverse Response"

    base_score = 0.0
    reason_parts = []
    factor_parts = []

    # 1. Skin type alignment
    p_skin = product.skin_type_suitability.lower()
    if user_skin_type in p_skin or p_skin == "all":
        base_score += SCORE_EXACT_SKIN_MATCH if user_skin_type in p_skin else SCORE_UNIVERSAL_SKIN_MATCH
        reason_parts.append(f"Formulated for {user_skin_type} skin")

    # 2. Concern matching
    p_desc = (product.description or "").lower()
    p_name = product.name.lower()
    concern_score = 0.0
    for c in user_concerns:
        if c in p_desc or c in p_name:
            concern_score += SCORE_CONCERN_MATCH
            reason_parts.append(f"Targets {c}")
    base_score += min(concern_score, 30.0)

    # 3. Comedogenic and irritancy safety
    max_comedo = 0
    max_irrit = 0
    for pi in product.product_ingredients:
        if pi.ingredient:
            max_comedo = max(max_comedo, pi.ingredient.comedogenic_rating or 0)
            max_irrit = max(max_irrit, pi.ingredient.irritancy_rating or 0)

    if max_comedo <= 1:
        base_score += SCORE_LOW_COMEDOGENIC
    elif max_comedo >= 4:
        base_score += PENALTY_HIGH_COMEDOGENIC

    if max_irrit <= 1:
        base_score += SCORE_LOW_IRRITANCY

    # 4. Budget fit (INR thresholds shared with standard recommender)
    price_val = float(product.price or 0.0)
    if matches_budget(user_budget, price_val):
        base_score += SCORE_BUDGET_MATCH

    # ---------------------------------------------------------
    # DYNAMIC UNWEIGHTED MODIFIERS: Delta(p) = S_new(p) - S_base(p)
    # ---------------------------------------------------------
    raw_delta = 0.0

    # A. Longitudinal Trend Modulation
    cat_name = product.category.name.lower() if product.category else ""
    if trend == "DECLINING":
        # Skin showing increased redness or degradation -> boost barrier soothing
        if any(term in p_desc for term in ["ceramide", "cica", "centella", "panthenol", "soothing", "barrier"]):
            raw_delta += 25.0
            factor_parts.append(f"+{25.0 * adaptive_weight:.1f}pts Barrier Recovery (declining trend)")
        # Penalize harsh exfoliants when barrier is declining
        if any(term in p_desc for term in ["glycolic", "salicylic", "scrub", "peeling"]):
            raw_delta += -20.0
            factor_parts.append(f"{-20.0 * adaptive_weight:.1f}pts Active De-escalation (declining trend)")

    elif trend == "IMPROVING":
        # Skin is responding well -> maintain barrier, permit gentle refinement
        if any(term in p_desc for term in ["antioxidant", "hydrating", "maintenance", "niacinamide"]):
            raw_delta += 15.0
            factor_parts.append(f"+{15.0 * adaptive_weight:.1f}pts Regimen Reinforcement (improving trend)")

    # B. Real Environmental Context Modulation
    if env_context:
        uv = float(env_context.uv_index or 0.0)
        temp = float(env_context.temperature or 25.0)
        humid = float(env_context.humidity or 50.0)

        # High UV Index (>= 6) -> Boost Sunscreen and Photoprotection
        if uv >= 6.0 and "sunscreen" in cat_name:
            raw_delta += 20.0
            factor_parts.append(f"+{20.0 * adaptive_weight:.1f}pts Elevated UV Photoprotection (UV {uv:.1f})")

        # High Humidity (> 75%) -> Favor lightweight gel textures, penalize heavy balms
        if humid > 75.0:
            if any(term in p_desc for term in ["gel", "water", "lightweight", "oil-free"]):
                raw_delta += 12.0
                factor_parts.append(f"+{12.0 * adaptive_weight:.1f}pts High-Humidity Lightweight Texture ({humid:.0f}%)")
            elif any(term in p_desc for term in ["rich", "balm", "butter", "heavy"]):
                raw_delta += -12.0
                factor_parts.append(f"{-12.0 * adaptive_weight:.1f}pts Humidity Occlusive Dampening ({humid:.0f}%)")

        # Low Humidity (< 35%) -> Boost rich humectants and ceramides
        if humid < 35.0:
            if any(term in p_desc for term in ["ceramide", "hyaluronic", "deeply hydrating", "nourishing"]):
                raw_delta += 15.0
                factor_parts.append(f"+{15.0 * adaptive_weight:.1f}pts Low-Humidity Barrier Fortification ({humid:.0f}%)")

    # C. Adherence & Routine Influence
    if product.id in adherence_penalty_product_ids:
        raw_delta += -10.0
        factor_parts.append(f"{-10.0 * adaptive_weight:.1f}pts Low Historical Adherence")

    # Final Score computation: S_final(p) = S_base(p) + A(R) * Delta(p)
    base_score_dec = Decimal(str(round(base_score, 2)))
    delta_score_dec = Decimal(str(round(raw_delta, 2)))
    final_score_val = max(min(base_score + (adaptive_weight * raw_delta), 100.0), 5.0)
    final_score = Decimal(str(round(final_score_val, 2)))

    match_reason = ". ".join(reason_parts) if reason_parts else "Safe general formulation profile"
    supporting_factors = "; ".join(factor_parts) if factor_parts else "Standard baseline formulation parameters"

    return final_score, base_score_dec, delta_score_dec, "SAFE", match_reason, supporting_factors


# ==============================================================================
# 6. MAIN ADAPTIVE PIPELINE EXECUTION
# ==============================================================================
def execute_adaptive_recommendation(
    db: Session,
    user_email: str
) -> AdaptiveRecommendationResultDto:
    """
    Executes the end-to-end Reliability-Gated Longitudinal Adaptive Recommendation.
    """
    user = db.query(User).filter(User.email == user_email.lower().strip()).first()
    if not user:
        raise ValueError("User not found")

    user_profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    skin_profile = db.query(SkinProfile).filter(SkinProfile.user_id == user.id).first()

    # Get latest facial analysis
    current_analysis = (
        db.query(SkinAnalysis)
        .filter(SkinAnalysis.user_id == user.id)
        .order_by(SkinAnalysis.created_at.desc())
        .first()
    )

    # Get latest real environmental context
    env_context = (
        db.query(EnvironmentContext)
        .filter(EnvironmentContext.user_id == user.id)
        .order_by(EnvironmentContext.recorded_at.desc())
        .first()
    )

    # Check for previous recommendation
    previous_rec = (
        db.query(Recommendation)
        .filter(Recommendation.user_id == user.id)
        .order_by(Recommendation.created_at.desc())
        .first()
    )

    # 1. Evidence Extraction & Consistency Analysis
    evidence, meta, is_contradictory = extract_evidence_components(
        db, user, current_analysis, env_context
    )
    contradiction_score = meta["contradiction_score"]
    consistency_factor = compute_consistency_factor(contradiction_score)

    # 2. Evidence Reliability Calculation (using quantitative contradiction score)
    reliability_score, reliability_level = calculate_reliability_score(evidence, contradiction_score)

    # 3. Longitudinal Trend Detection
    trend, delta_map = detect_longitudinal_trend(db, user.id)

    # 4. Reliability Gate Evaluation
    adaptation_level, adaptive_weight, gate_reasoning = evaluate_reliability_gate(
        reliability_score, trend, has_previous_rec=bool(previous_rec)
    )

    # 5. Handle RETAIN_PREVIOUS Gate Condition
    if adaptation_level == "RETAIN_PREVIOUS" and previous_rec:
        # Always re-check current restrictions and breakout reports before retaining
        user_restrictions = (
            db.query(IngredientRestriction)
            .filter(IngredientRestriction.user_id == user.id)
            .all()
        )
        user_restricted_ids = {r.ingredient_id for r in user_restrictions}
        restricted_names = sorted({
            r.ingredient.inci_name
            for r in user_restrictions
            if r.ingredient and r.ingredient.inci_name
        })

        all_feedbacks = db.query(Feedback).filter(Feedback.user_id == user.id).all()
        breakout_product_ids = {f.product_id for f in all_feedbacks if f.caused_breakout}

        ordered_prev_items = sorted(previous_rec.items, key=lambda item: item.rank_order)
        prev_dtos: List[RecommendationItemDto] = []
        excluded_by_restriction: List[str] = []
        excluded_by_breakout: List[str] = []
        matched_restricted_names: List[str] = []
        matched_restricted_set = set()

        for item in ordered_prev_items:
            prod = item.product
            if not prod:
                continue

            matched_ings = [
                pi.ingredient.inci_name if (pi.ingredient and pi.ingredient.inci_name) else f"ingredient #{pi.ingredient_id}"
                for pi in prod.product_ingredients
                if pi.ingredient_id in user_restricted_ids
            ]
            is_restricted = bool(matched_ings)
            is_breakout = prod.id in breakout_product_ids

            if is_restricted or is_breakout:
                if is_restricted:
                    excluded_by_restriction.append(prod.name)
                    for ing_name in matched_ings:
                        if ing_name not in matched_restricted_set:
                            matched_restricted_set.add(ing_name)
                            matched_restricted_names.append(ing_name)
                if is_breakout:
                    excluded_by_breakout.append(prod.name)
                continue

            prev_dtos.append(
                RecommendationItemDto(
                    id=item.id,
                    product=_build_product_dto(prod),
                    rankOrder=item.rank_order,
                    matchScore=Decimal(str(item.match_score)),
                    safetyStatus=item.safety_status,
                    matchReason=item.match_reason,
                    supportingFactors=f"RETAINED_PREVIOUS: {item.supporting_factors or ''}",
                )
            )

        excluded_all = list(dict.fromkeys(excluded_by_restriction + excluded_by_breakout))
        has_safety_override = bool(excluded_all)

        if has_safety_override:
            for new_rank, dto in enumerate(prev_dtos, start=1):
                dto.rank_order = new_rank

        am_desc = "Previous verified daytime routine (Retained)"
        pm_desc = "Previous verified evening routine (Retained)"
        if has_safety_override:
            am_desc = "Previous daytime routine (Retained; filtered for current safety exclusions)"
            pm_desc = "Previous evening routine (Retained; filtered for current safety exclusions)"

        am_routine = _build_routine_group("AM Morning Routine", am_desc, prev_dtos, True)
        pm_routine = _build_routine_group(
            "PM Evening Routine",
            pm_desc,
            prev_dtos,
            False,
            avoid_product_ids={step.product.id for step in am_routine.steps},
        )

        if has_safety_override:
            if not am_routine.steps:
                am_routine.description = "No safe retained AM products remain after current safety filtering"
            if not pm_routine.steps:
                pm_routine.description = "No safe retained PM products remain after current safety filtering"

        final_rec_dto = RecommendationResponseDto(
            id=previous_rec.id,
            status="RETAINED_PREVIOUS",
            createdAt=as_utc(previous_rec.created_at),
            userSkinType=skin_profile.self_reported_skin_type if skin_profile else "normal",
            userPrimaryConcerns=skin_profile.primary_concerns.split(",") if skin_profile and skin_profile.primary_concerns else [],
            filteredOutAllergenicIngredients=restricted_names,
            allRankedProducts=prev_dtos,
            amRoutine=am_routine,
            pmRoutine=pm_routine,
        )

        feedback_influence: Dict[str, Any] = {"feedback_count": meta["feedback_count"]}
        explanation = f"Gate triggered RETAIN_PREVIOUS. {gate_reasoning}"

        if has_safety_override:
            reason_parts = []
            if excluded_by_restriction:
                ing_text = ", ".join(matched_restricted_names)
                reason_parts.append(
                    f"restricted ingredients [{ing_text}]: {', '.join(excluded_by_restriction)}"
                )
            if excluded_by_breakout:
                reason_parts.append(
                    f"reported breakout(s): {', '.join(excluded_by_breakout)}"
                )
            override_details = "; ".join(reason_parts)

            if not prev_dtos:
                override_msg = (
                    f"Safety override applied: removed all {len(excluded_all)} previously recommended product(s) "
                    f"due to {override_details}. No unsafe fallback products were reintroduced. "
                    f"Please update your restrictions or add more skin/context evidence to generate a new safe routine."
                )
            else:
                empty_slots = []
                if not am_routine.steps:
                    empty_slots.append("AM")
                if not pm_routine.steps:
                    empty_slots.append("PM")
                empty_note = (
                    f" The {' and '.join(empty_slots)} routine now has no safe retained products."
                    if empty_slots else ""
                )
                override_msg = (
                    f"Safety override applied: removed {len(excluded_all)} previously recommended product(s) "
                    f"due to {override_details}.{empty_note} No unsafe fallback products were reintroduced."
                )

            explanation = f"{explanation} {override_msg}"
            feedback_influence.update({
                "safety_override": True,
                "excluded_products": excluded_all,
                "excluded_by_restriction": excluded_by_restriction,
                "excluded_by_breakout": excluded_by_breakout,
                "matched_restricted_ingredients": matched_restricted_names,
            })

        return AdaptiveRecommendationResultDto(
            reliabilityScore=reliability_score,
            reliabilityLevel=reliability_level,
            longitudinalTrend=trend,
            adaptationLevel=adaptation_level,
            adaptationFactor=0.0,
            evidenceBreakdown=AdaptiveEvidenceBreakdownDto(
                currentEvidence=evidence["current_evidence"],
                historyEvidence=evidence["history_evidence"],
                envEvidence=evidence["env_evidence"],
                usageEvidence=evidence["usage_evidence"],
                feedbackEvidence=evidence["feedback_evidence"],
                isContradictory=is_contradictory,
                contradictionScore=contradiction_score,
                consistencyFactor=consistency_factor,
            ),
            environmentalInfluence={
                "has_data": bool(env_context),
                "temperature": float(env_context.temperature) if env_context and env_context.temperature else None,
                "humidity": float(env_context.humidity) if env_context and env_context.humidity else None,
                "uv_index": float(env_context.uv_index) if env_context and env_context.uv_index else None,
            },
            usageInfluence={"logged_applications": meta["usage_log_count"]},
            feedbackInfluence=feedback_influence,
            previousRecommendationId=previous_rec.id,
            retainedPrevious=True,
            finalRecommendation=final_rec_dto,
            explanation=explanation,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    # 6. Generate Dynamically Adapted Regimen
    cv_skin_type = (
        current_analysis.detected_skin_type.lower().strip()
        if current_analysis and current_analysis.detected_skin_type
        and current_analysis.detected_skin_type.lower().strip() != "unknown"
        else None
    )
    user_skin_type = (
        skin_profile.self_reported_skin_type.lower().strip()
        if skin_profile and skin_profile.self_reported_skin_type
        else (cv_skin_type or "normal")
    )
    user_budget = (
        user_profile.budget_level.upper().strip()
        if user_profile and user_profile.budget_level
        else "MEDIUM"
    )

    user_concerns = []
    if skin_profile and skin_profile.primary_concerns:
        for c in skin_profile.primary_concerns.split(","):
            c_clean = c.strip().lower()
            if c_clean:
                user_concerns.append(c_clean)
    elif current_analysis and current_analysis.notes:
        for c in current_analysis.notes.split(","):
            c_clean = c.strip().lower()
            if c_clean and " " not in c_clean:
                user_concerns.append(c_clean)

    user_restrictions = db.query(IngredientRestriction).filter(IngredientRestriction.user_id == user.id).all()
    user_restricted_ids = {r.ingredient_id for r in user_restrictions}
    restricted_names = [r.ingredient.inci_name for r in user_restrictions if r.ingredient]

    # Gather feedback breakout penalties
    all_feedbacks = db.query(Feedback).filter(Feedback.user_id == user.id).all()
    breakout_product_ids = {f.product_id for f in all_feedbacks if f.caused_breakout}

    active_products = db.query(Product).filter(Product.is_active == True).all()

    ranked_items: List[Tuple[Product, Decimal, Decimal, Decimal, str, str, str]] = []
    for prod in active_products:
        final_score, base_score, delta_score, status, reason, supporting = score_product_adaptively(
            product=prod,
            user_skin_type=user_skin_type,
            user_concerns=user_concerns,
            user_budget=user_budget,
            user_restricted_ids=user_restricted_ids,
            trend=trend,
            delta_map=delta_map,
            env_context=env_context,
            adherence_penalty_product_ids=set(),
            breakout_product_ids=breakout_product_ids,
            adaptive_weight=adaptive_weight,
        )
        if status != "EXCLUDED":
            ranked_items.append((prod, final_score, base_score, delta_score, status, reason, supporting))

    ranked_items.sort(key=lambda x: x[1], reverse=True)

    # Supersede previous active recommendations
    db.query(Recommendation).filter(
        Recommendation.user_id == user.id,
        Recommendation.status == "ACTIVE"
    ).update({"status": "SUPERSEDED"})

    # Persist New Adaptive Recommendation
    new_rec = Recommendation(
        user_id=user.id,
        skin_analysis_id=current_analysis.id if current_analysis else None,
        environment_context_id=env_context.id if env_context else None,
        routine_type="ADAPTIVE",
        status="ACTIVE",
    )
    db.add(new_rec)
    db.commit()
    db.refresh(new_rec)

    all_ranked_dtos: List[RecommendationItemDto] = []
    for rank_idx, (prod, final_score, base_score, delta_score, status, reason, supporting) in enumerate(ranked_items, start=1):
        rec_item = RecommendationItem(
            recommendation_id=new_rec.id,
            product_id=prod.id,
            rank_order=rank_idx,
            match_score=final_score,
            safety_status=status,
            match_reason=reason,
            supporting_factors=json.dumps({
                "factors": supporting,
                "reliability_score": reliability_score,
                "contradiction_score": contradiction_score,
                "consistency_factor": consistency_factor,
                "adaptation_level": adaptation_level,
                "adaptation_factor": adaptive_weight,
                "base_score": float(base_score),
                "delta_score": float(delta_score),
                "trend": trend
            }),
        )
        db.add(rec_item)
        all_ranked_dtos.append(
            RecommendationItemDto(
                id=rank_idx,
                product=_build_product_dto(prod),
                rankOrder=rank_idx,
                matchScore=final_score,
                baseScore=base_score,
                deltaScore=delta_score,
                safetyStatus=status,
                matchReason=reason,
                supportingFactors=supporting,
            )
        )

    db.commit()

    am_routine = _build_routine_group(
        "Adaptive AM Morning Routine",
        f"Dynamic daytime regimen modulated by {adaptation_level} (Weight: {adaptive_weight:.1f})",
        all_ranked_dtos,
        is_am=True,
    )
    pm_routine = _build_routine_group(
        "Adaptive PM Evening Routine",
        f"Dynamic evening restorative regimen modulated by {adaptation_level} (Trend: {trend})",
        all_ranked_dtos,
        is_am=False,
        avoid_product_ids={step.product.id for step in am_routine.steps},
    )

    final_rec_dto = RecommendationResponseDto(
        id=new_rec.id,
        status="ACTIVE",
        createdAt=as_utc(new_rec.created_at),
        userSkinType=user_skin_type,
        userPrimaryConcerns=user_concerns,
        filteredOutAllergenicIngredients=restricted_names,
        allRankedProducts=all_ranked_dtos,
        amRoutine=am_routine,
        pmRoutine=pm_routine,
    )

    explanation = (
        f"Reliability Score: {reliability_score:.2f} ({reliability_level}). "
        f"Longitudinal Trend: {trend}. "
        f"Gate Status: {adaptation_level}. "
        f"{gate_reasoning}"
    )

    return AdaptiveRecommendationResultDto(
        reliabilityScore=reliability_score,
        reliabilityLevel=reliability_level,
        longitudinalTrend=trend,
        adaptationLevel=adaptation_level,
        adaptationFactor=adaptive_weight,
        evidenceBreakdown=AdaptiveEvidenceBreakdownDto(
            currentEvidence=evidence["current_evidence"],
            historyEvidence=evidence["history_evidence"],
            envEvidence=evidence["env_evidence"],
            usageEvidence=evidence["usage_evidence"],
            feedbackEvidence=evidence["feedback_evidence"],
            isContradictory=is_contradictory,
            contradictionScore=contradiction_score,
            consistencyFactor=consistency_factor,
        ),
        environmentalInfluence={
            "has_data": bool(env_context),
            "temperature": float(env_context.temperature) if env_context and env_context.temperature else None,
            "humidity": float(env_context.humidity) if env_context and env_context.humidity else None,
            "uv_index": float(env_context.uv_index) if env_context and env_context.uv_index else None,
        },
        usageInfluence={"logged_applications": meta["usage_log_count"]},
        feedbackInfluence={"feedback_count": meta["feedback_count"]},
        previousRecommendationId=previous_rec.id if previous_rec else None,
        retainedPrevious=False,
        finalRecommendation=final_rec_dto,
        explanation=explanation,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
