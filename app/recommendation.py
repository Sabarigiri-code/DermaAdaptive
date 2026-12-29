from decimal import Decimal
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models import (
    as_utc,
    utc_iso,
    User,
    UserProfile,
    SkinProfile,
    IngredientRestriction,
    Feedback,
    Product,
    ProductCategory,
    ProductIngredient,
    Recommendation,
    RecommendationItem,
    SkinAnalysis,
    EnvironmentContext,
)
from app.schemas import (
    ProductDto,
    RecommendationItemDto,
    RoutineRecommendationDto,
    RecommendationResponseDto,
    RecommendationHistoryItemDto,
    ProductAlternativeDto,
    ProductAlternativesResponseDto,
)

# Explainable Scoring Constants (Viva-Friendly)
SCORE_EXACT_SKIN_MATCH = 30.0
SCORE_UNIVERSAL_SKIN_MATCH = 20.0
SCORE_CONCERN_MATCH = 15.0
MAX_CONCERN_SCORE = 30.0
SCORE_LOW_COMEDOGENIC = 10.0
SCORE_LOW_IRRITANCY = 10.0
PENALTY_HIGH_COMEDOGENIC = -15.0
SCORE_BUDGET_MATCH = 10.0
BUDGET_LOW_MAX_INR = 600.0
BUDGET_MEDIUM_MAX_INR = 1200.0


def matches_budget(user_budget: str, price_val: float) -> bool:
    """Returns True when an INR product price satisfies the user's budget tier."""
    normalized = (user_budget or "").strip().upper()
    if normalized == "LOW":
        return price_val <= BUDGET_LOW_MAX_INR
    if normalized == "MEDIUM":
        return price_val <= BUDGET_MEDIUM_MAX_INR
    if normalized == "HIGH":
        return True
    return False


def _build_product_dto(product: Product) -> ProductDto:
    return ProductDto(
        id=product.id,
        name=product.name,
        brand=product.brand,
        categoryId=product.category.id if product.category else None,
        categoryName=product.category.name if product.category else None,
        stepOrder=product.category.step_order if product.category else 1,
        skinTypeSuitability=product.skin_type_suitability,
        price=Decimal(str(product.price)),
        description=product.description,
        usageInstructions=product.usage_instructions,
        imageUrl=product.image_url,
    )


def _slot_suitability_score(item: RecommendationItemDto, is_am: bool) -> float:
    """
    Scores how well a product fits Morning/Daytime (light, protective) vs
    Evening/Nighttime (dark, restorative/exfoliating) conditions.
    """
    prod = item.product
    name = (prod.name or "").lower()
    desc = (prod.description or "").lower()
    instructions = (prod.usage_instructions or "").lower()
    text = f" {name} {desc} {instructions} "
    score = 0.0

    pm_only_terms = (" pm ", "night", "overnight", "sleep", "bedtime")
    am_only_terms = (" am ", "good morning", "morning", "daytime", " spf", "sunscreen", "relief sun", "anthelios")
    exfoliant_terms = ("salicylic", "glycolic", "bha", "aha", "retinol", "exfoliat")
    daytime_terms = ("water gel", "lightweight", "refreshing", "niacinamide", "hyaluronic", "oil-free", "green tea", "ectoin", "zinc oxide", "fluid")
    nighttime_terms = ("double repair", "barrier repair", "recovery", "restorative", "snail", "ceramide", "gentle", "hydrating", "creamy", "pore cleansing", "soothing")

    if is_am:
        if any(t in text for t in pm_only_terms):
            score -= 60.0
        if any(t in text for t in exfoliant_terms):
            score -= 25.0
        for t in am_only_terms:
            if t in text:
                score += 25.0
                break
        for t in daytime_terms:
            if t in text:
                score += 10.0
    else:
        if any(t in text for t in am_only_terms):
            score -= 60.0
        for t in pm_only_terms:
            if t in text:
                score += 30.0
                break
        for t in exfoliant_terms:
            if t in text:
                score += 20.0
                break
        for t in nighttime_terms:
            if t in text:
                score += 10.0

    return score


def _build_routine_group(
    routine_name: str,
    description: str,
    ranked_items: List[RecommendationItemDto],
    is_am: bool,
    avoid_product_ids: Optional[set] = None,
) -> RoutineRecommendationDto:
    steps: List[RecommendationItemDto] = []
    target_categories = ["Cleanser", "Toner", "Serum", "Moisturizer"]
    if is_am:
        target_categories.append("Sunscreen")

    used_in_other_slot = avoid_product_ids or set()

    for cat_name in target_categories:
        cat_candidates = [
            item for item in ranked_items
            if item.product.category_name and item.product.category_name.strip().lower() == cat_name.lower()
        ]
        if not cat_candidates:
            continue

        # Sort by combined match score + AM/PM suitability while preserving tie-break order
        def _rank_key(item: RecommendationItemDto):
            slot_adj = _slot_suitability_score(item, is_am=is_am)
            is_distinct = 1 if item.product.id not in used_in_other_slot else 0
            return (float(item.match_score) + slot_adj, is_distinct, float(item.match_score))

        distinct_candidates = [c for c in cat_candidates if c.product.id not in used_in_other_slot]
        pool = distinct_candidates if distinct_candidates else cat_candidates
        best_item = max(pool, key=_rank_key)
        steps.append(best_item)

    return RoutineRecommendationDto(
        routineName=routine_name,
        description=description,
        steps=steps,
    )


def generate_recommendations_with_message(
    db: Session,
    user_email: str,
) -> Tuple[RecommendationResponseDto, str]:
    user = db.query(User).filter(User.email == user_email.lower().strip()).first()
    if not user:
        raise ValueError("User not found")

    user_profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    skin_profile = db.query(SkinProfile).filter(SkinProfile.user_id == user.id).first()

    # Latest analysis and environment context links if available
    latest_analysis = (
        db.query(SkinAnalysis)
        .filter(SkinAnalysis.user_id == user.id)
        .order_by(SkinAnalysis.created_at.desc())
        .first()
    )
    latest_env = (
        db.query(EnvironmentContext)
        .filter(EnvironmentContext.user_id == user.id)
        .order_by(EnvironmentContext.recorded_at.desc())
        .first()
    )

    cv_skin_type = (
        latest_analysis.detected_skin_type.lower().strip()
        if latest_analysis and latest_analysis.detected_skin_type
        and latest_analysis.detected_skin_type.lower().strip() != "unknown"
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
    sensitivity = (
        skin_profile.sensitivity_level.upper().strip()
        if skin_profile and skin_profile.sensitivity_level
        else "MODERATE"
    )

    concerns_list: List[str] = []
    if skin_profile and skin_profile.primary_concerns:
        for c in skin_profile.primary_concerns.split(","):
            cleaned = c.strip().lower()
            if cleaned:
                concerns_list.append(cleaned)
    elif latest_analysis and latest_analysis.notes:
        for c in latest_analysis.notes.split(","):
            cleaned = c.strip().lower()
            if cleaned and " " not in cleaned:
                concerns_list.append(cleaned)

    # 1. Fetch User Restricted Ingredients & Breakout Reports (Stage 1: Hard Safety Filter)
    user_restrictions = db.query(IngredientRestriction).filter(
        IngredientRestriction.user_id == user.id
    ).all()
    restricted_ids = {r.ingredient_id for r in user_restrictions}
    restricted_names = [r.ingredient.inci_name for r in user_restrictions if r.ingredient]

    user_feedbacks = db.query(Feedback).filter(Feedback.user_id == user.id).all()
    breakout_product_ids = {f.product_id for f in user_feedbacks if f.caused_breakout}

    # 2. Load active products
    all_products = db.query(Product).filter(Product.is_active == True).all()
    candidates = []
    excluded_by_restriction: List[str] = []
    excluded_by_breakout: List[str] = []
    matched_restricted_names: List[str] = []
    matched_restricted_set = set()

    for product in all_products:
        product_ingredients = (
            db.query(ProductIngredient)
            .filter(ProductIngredient.product_id == product.id)
            .all()
        )

        # Stage 1: HARD SAFETY FILTER (restricted ingredients & user-reported breakouts)
        matched_ings = [
            pi.ingredient.inci_name if (pi.ingredient and pi.ingredient.inci_name) else f"ingredient #{pi.ingredient_id}"
            for pi in product_ingredients
            if pi.ingredient_id in restricted_ids
        ]
        is_restricted = bool(matched_ings)
        is_breakout = product.id in breakout_product_ids
        if is_restricted or is_breakout:
            if is_restricted:
                excluded_by_restriction.append(product.name)
                for ing_name in matched_ings:
                    if ing_name not in matched_restricted_set:
                        matched_restricted_set.add(ing_name)
                        matched_restricted_names.append(ing_name)
            if is_breakout:
                excluded_by_breakout.append(product.name)
            continue

        # Stage 2: SKIN TYPE COMPATIBILITY
        total_score = 0.0
        reasons = []
        supporting_factors = []

        suitability = product.skin_type_suitability.lower()
        if user_skin_type in suitability:
            total_score += SCORE_EXACT_SKIN_MATCH
            reasons.append(f"Specifically formulated for {user_skin_type} skin")
        elif "all" in suitability:
            total_score += SCORE_UNIVERSAL_SKIN_MATCH
            reasons.append("Universally suitable across all skin types")
        else:
            total_score += 5.0
            supporting_factors.append(f"Not optimized for {user_skin_type} skin type")

        # Stage 3: CONCERN MATCHING
        concern_score = 0.0
        product_desc = (product.description or "").lower()

        for user_concern in concerns_list:
            concern_matched = False
            if user_concern in product_desc:
                concern_matched = True
            else:
                for pi in product_ingredients:
                    if pi.ingredient and pi.ingredient.function_description:
                        if user_concern in pi.ingredient.function_description.lower():
                            concern_matched = True
                            break

            if concern_matched:
                concern_score += SCORE_CONCERN_MATCH
                reasons.append(f"Targets primary concern: {user_concern}")
                if concern_score >= MAX_CONCERN_SCORE:
                    break

        total_score += concern_score

        # Stage 4: INGREDIENT SUITABILITY (Comedogenic & Irritancy)
        max_comedogenic = 0
        max_irritancy = 0

        for pi in product_ingredients:
            if pi.ingredient:
                if pi.ingredient.comedogenic_rating and pi.ingredient.comedogenic_rating > max_comedogenic:
                    max_comedogenic = pi.ingredient.comedogenic_rating
                if pi.ingredient.irritancy_rating and pi.ingredient.irritancy_rating > max_irritancy:
                    max_irritancy = pi.ingredient.irritancy_rating

        if max_comedogenic <= 1:
            total_score += SCORE_LOW_COMEDOGENIC
            supporting_factors.append("Non-comedogenic formula (won't clog pores)")
        elif max_comedogenic >= 4 and (user_skin_type == "oily" or "acne" in concerns_list):
            total_score += PENALTY_HIGH_COMEDOGENIC
            supporting_factors.append("Caution: contains higher pore-clogging ingredients for oily skin")

        if max_irritancy <= 1 and sensitivity == "HIGH":
            total_score += SCORE_LOW_IRRITANCY
            supporting_factors.append("Ultra-gentle formula suited for sensitive skin")

        # Stage 5: BUDGET MATCHING (INR thresholds shared with adaptive engine)
        price_val = float(product.price or 0.0)
        if matches_budget(user_budget, price_val):
            total_score += SCORE_BUDGET_MATCH
            if user_budget == "LOW":
                supporting_factors.append(f"Fits affordable budget preference (<= ₹{int(BUDGET_LOW_MAX_INR)})")
            elif user_budget == "MEDIUM":
                supporting_factors.append(f"Fits mid-range budget preference (<= ₹{int(BUDGET_MEDIUM_MAX_INR)})")
            elif user_budget == "HIGH":
                supporting_factors.append("Matches flexible/premium budget preference (all INR price tiers)")

        final_score = max(10.0, min(100.0, total_score))
        primary_reason = ". ".join(reasons) if reasons else "General routine compatibility"
        factors_text = ". ".join(supporting_factors) if supporting_factors else "Standard formulation safety"

        candidates.append({
            "product": product,
            "score": round(final_score, 2),
            "reason": primary_reason,
            "supporting_factors": factors_text,
        })

    candidates.sort(key=lambda x: x["score"], reverse=True)

    # 3. Save Recommendation Record to Database
    prev_active = (
        db.query(Recommendation)
        .filter(Recommendation.user_id == user.id, Recommendation.status == "ACTIVE")
        .order_by(Recommendation.created_at.desc())
        .first()
    )
    if prev_active:
        prev_active.status = "SUPERSEDED"
        db.flush()

    new_recommendation = Recommendation(
        user_id=user.id,
        skin_analysis_id=latest_analysis.id if latest_analysis else None,
        environment_context_id=latest_env.id if latest_env else None,
        routine_type="AM_PM",
        status="ACTIVE",
    )
    db.add(new_recommendation)
    db.flush()
    db.refresh(new_recommendation)

    all_ranked_dtos: List[RecommendationItemDto] = []
    items_to_save: List[RecommendationItem] = []

    for rank, cand in enumerate(candidates, start=1):
        score_dec = Decimal(str(cand["score"]))
        rec_item = RecommendationItem(
            recommendation_id=new_recommendation.id,
            product_id=cand["product"].id,
            rank_order=rank,
            match_score=score_dec,
            safety_status="SAFE",
            match_reason=cand["reason"],
            supporting_factors=cand["supporting_factors"],
        )
        items_to_save.append(rec_item)

        item_dto = RecommendationItemDto(
            id=None,
            product=_build_product_dto(cand["product"]),
            rankOrder=rank,
            matchScore=score_dec,
            safetyStatus="SAFE",
            matchReason=cand["reason"],
            supportingFactors=cand["supporting_factors"],
        )
        all_ranked_dtos.append(item_dto)

    db.add_all(items_to_save)
    db.commit()

    am_desc = "Daily daytime protective and hydrating routine"
    pm_desc = "Nighttime restorative, cell renewal and barrier routine"

    excluded_all = list(dict.fromkeys(excluded_by_restriction + excluded_by_breakout))
    has_breakout_exclusion = bool(excluded_by_breakout)

    am_routine = _build_routine_group(
        "AM Morning Routine",
        am_desc,
        all_ranked_dtos,
        is_am=True,
    )
    pm_routine = _build_routine_group(
        "PM Evening Routine",
        pm_desc,
        all_ranked_dtos,
        is_am=False,
        avoid_product_ids={step.product.id for step in am_routine.steps},
    )

    message = "Recommendations generated successfully"
    if excluded_all and (has_breakout_exclusion or not all_ranked_dtos):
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
        details = "; ".join(reason_parts)

        if not all_ranked_dtos:
            am_routine.description = "No safe AM products remain after current safety filtering"
            pm_routine.description = "No safe PM products remain after current safety filtering"
            message = (
                f"No safe products remain: excluded all {len(excluded_all)} active product(s) "
                f"due to {details}. No unsafe fallback products were reintroduced."
            )
        else:
            empty_slots = []
            if not am_routine.steps:
                am_routine.description = "No safe AM products remain after current safety filtering"
                empty_slots.append("AM")
            if not pm_routine.steps:
                pm_routine.description = "No safe PM products remain after current safety filtering"
                empty_slots.append("PM")
            empty_note = (
                f" The {' and '.join(empty_slots)} routine now has no safe products."
                if empty_slots else ""
            )
            message = (
                f"Recommendations generated successfully (filtered {len(excluded_all)} product(s) "
                f"due to {details}.{empty_note} No unsafe fallback products were reintroduced.)"
            )

    dto = RecommendationResponseDto(
        id=new_recommendation.id,
        status=new_recommendation.status,
        createdAt=as_utc(new_recommendation.created_at),
        userSkinType=user_skin_type,
        userPrimaryConcerns=concerns_list,
        filteredOutAllergenicIngredients=restricted_names,
        allRankedProducts=all_ranked_dtos,
        amRoutine=am_routine,
        pmRoutine=pm_routine,
    )
    return dto, message


def generate_recommendations(db: Session, user_email: str) -> RecommendationResponseDto:
    dto, _ = generate_recommendations_with_message(db, user_email)
    return dto


def get_latest_recommendation_with_message(
    db: Session,
    user_email: str,
) -> Tuple[Optional[RecommendationResponseDto], str]:
    user = db.query(User).filter(User.email == user_email.lower().strip()).first()
    if not user:
        raise ValueError("User not found")

    rec = (
        db.query(Recommendation)
        .filter(Recommendation.user_id == user.id, Recommendation.status == "ACTIVE")
        .order_by(Recommendation.created_at.desc())
        .first()
    )

    if not rec:
        return None, "No recommendation generated yet. Upload and analyze a facial photo first."

    items = (
        db.query(RecommendationItem)
        .filter(RecommendationItem.recommendation_id == rec.id)
        .order_by(RecommendationItem.rank_order.asc())
        .all()
    )

    # Re-check current user's ingredient restrictions and breakout reports without mutating DB history
    user_restrictions = db.query(IngredientRestriction).filter(
        IngredientRestriction.user_id == user.id
    ).all()
    user_restricted_ids = {r.ingredient_id for r in user_restrictions}
    restricted_names = sorted({
        r.ingredient.inci_name
        for r in user_restrictions
        if r.ingredient and r.ingredient.inci_name
    })

    user_feedbacks = db.query(Feedback).filter(Feedback.user_id == user.id).all()
    breakout_product_ids = {f.product_id for f in user_feedbacks if f.caused_breakout}

    all_ranked_dtos: List[RecommendationItemDto] = []
    excluded_by_restriction: List[str] = []
    excluded_by_breakout: List[str] = []
    matched_restricted_names: List[str] = []
    matched_restricted_set = set()

    for item in items:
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

        item_dto = RecommendationItemDto(
            id=item.id,
            product=_build_product_dto(prod),
            rankOrder=item.rank_order,
            matchScore=Decimal(str(item.match_score)),
            safetyStatus=item.safety_status,
            matchReason=item.match_reason,
            supportingFactors=item.supporting_factors,
        )
        all_ranked_dtos.append(item_dto)

    excluded_all = list(dict.fromkeys(excluded_by_restriction + excluded_by_breakout))
    has_safety_override = bool(excluded_all)

    if has_safety_override:
        for new_rank, dto in enumerate(all_ranked_dtos, start=1):
            dto.rank_order = new_rank

    skin_profile = db.query(SkinProfile).filter(SkinProfile.user_id == user.id).first()
    concerns_list: List[str] = []
    if skin_profile and skin_profile.primary_concerns:
        for c in skin_profile.primary_concerns.split(","):
            cleaned = c.strip().lower()
            if cleaned:
                concerns_list.append(cleaned)

    am_desc = "Daily daytime protective and hydrating routine"
    pm_desc = "Nighttime restorative, cell renewal and barrier routine"
    if has_safety_override:
        am_desc = "Daytime routine (filtered for current safety exclusions)"
        pm_desc = "Evening routine (filtered for current safety exclusions)"

    am_routine = _build_routine_group(
        "AM Morning Routine",
        am_desc,
        all_ranked_dtos,
        is_am=True,
    )
    pm_routine = _build_routine_group(
        "PM Evening Routine",
        pm_desc,
        all_ranked_dtos,
        is_am=False,
        avoid_product_ids={step.product.id for step in am_routine.steps},
    )

    message = "Latest recommendations retrieved"
    if has_safety_override:
        if not am_routine.steps:
            am_routine.description = "No safe AM products remain after current safety filtering"
        if not pm_routine.steps:
            pm_routine.description = "No safe PM products remain after current safety filtering"

        reason_parts: List[str] = []
        if excluded_by_restriction:
            ing_text = ", ".join(matched_restricted_names)
            reason_parts.append(
                f"restricted ingredients [{ing_text}]: {', '.join(excluded_by_restriction)}"
            )
        if excluded_by_breakout:
            reason_parts.append(
                f"reported breakout(s): {', '.join(excluded_by_breakout)}"
            )
        details = "; ".join(reason_parts)

        if not all_ranked_dtos:
            message = (
                f"Latest recommendation filtered: removed all {len(excluded_all)} saved product(s) "
                f"due to {details}. No unsafe fallback products were reintroduced; "
                f"please update your restrictions or generate a new safe routine."
            )
        else:
            empty_slots = []
            if not am_routine.steps:
                empty_slots.append("AM")
            if not pm_routine.steps:
                empty_slots.append("PM")
            empty_note = (
                f" The {' and '.join(empty_slots)} routine now has no safe products."
                if empty_slots else ""
            )
            message = (
                f"Latest recommendation filtered: removed {len(excluded_all)} saved product(s) "
                f"due to {details}.{empty_note} No unsafe fallback products were reintroduced."
            )

    dto = RecommendationResponseDto(
        id=rec.id,
        status=rec.status,
        createdAt=as_utc(rec.created_at),
        userSkinType=skin_profile.self_reported_skin_type if skin_profile else "normal",
        userPrimaryConcerns=concerns_list,
        filteredOutAllergenicIngredients=restricted_names,
        allRankedProducts=all_ranked_dtos,
        amRoutine=am_routine,
        pmRoutine=pm_routine,
    )
    return dto, message


def get_latest_recommendation(db: Session, user_email: str) -> RecommendationResponseDto:
    dto, _ = get_latest_recommendation_with_message(db, user_email)
    return dto


def get_recommendation_history(db: Session, user_id: int) -> List[RecommendationHistoryItemDto]:
    """
    Retrieves all previous recommendations for user (newest first).
    """
    recs = (
        db.query(Recommendation)
        .filter(Recommendation.user_id == user_id)
        .order_by(Recommendation.created_at.desc())
        .all()
    )

    result: List[RecommendationHistoryItemDto] = []
    for r in recs:
        items = [
            RecommendationItemDto(
                id=item.id,
                product=_build_product_dto(item.product),
                rankOrder=item.rank_order,
                matchScore=Decimal(str(item.match_score)),
                safetyStatus=item.safety_status,
                matchReason=item.match_reason,
                supportingFactors=item.supporting_factors,
            )
            for item in r.items
        ]
        result.append(
            RecommendationHistoryItemDto(
                id=r.id,
                routineType=r.routine_type,
                status=r.status,
                createdAt=utc_iso(r.created_at),
                itemsCount=len(items),
                items=items
            )
        )
    return result


def find_safe_alternatives(
    db: Session,
    user_email: str,
    product_id: int,
    slot: Optional[str] = None,
    limit: int = 5,
) -> Tuple[Optional[ProductAlternativesResponseDto], str]:
    """
    Finds safe same-category alternatives for a target product using existing
    restriction, breakout, skin-profile, INR budget, and AM/PM slot rules.
    Strictly read-only: never modifies active recommendations or saved routines.
    """
    user = db.query(User).filter(User.email == user_email.lower().strip()).first()
    if not user:
        raise ValueError("User not found")

    target = db.query(Product).filter(Product.id == product_id).first()
    if not target:
        return None, f"Product not found with ID: {product_id}"

    normalized_slot: Optional[str] = None
    if slot and slot.strip():
        candidate_slot = slot.strip().upper()
        if candidate_slot not in {"AM", "PM"}:
            raise ValueError("slot must be 'AM' or 'PM'.")
        normalized_slot = candidate_slot

    user_profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    skin_profile = db.query(SkinProfile).filter(SkinProfile.user_id == user.id).first()
    latest_analysis = (
        db.query(SkinAnalysis)
        .filter(SkinAnalysis.user_id == user.id)
        .order_by(SkinAnalysis.created_at.desc())
        .first()
    )

    cv_skin_type = (
        latest_analysis.detected_skin_type.lower().strip()
        if latest_analysis and latest_analysis.detected_skin_type
        and latest_analysis.detected_skin_type.lower().strip() != "unknown"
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
    sensitivity = (
        skin_profile.sensitivity_level.upper().strip()
        if skin_profile and skin_profile.sensitivity_level
        else "MODERATE"
    )

    concerns_list: List[str] = []
    if skin_profile and skin_profile.primary_concerns:
        for c in skin_profile.primary_concerns.split(","):
            cleaned = c.strip().lower()
            if cleaned:
                concerns_list.append(cleaned)
    elif latest_analysis and latest_analysis.notes:
        for c in latest_analysis.notes.split(","):
            cleaned = c.strip().lower()
            if cleaned and " " not in cleaned:
                concerns_list.append(cleaned)

    # Strictly authenticated user's own restrictions and breakout reports
    user_restrictions = db.query(IngredientRestriction).filter(
        IngredientRestriction.user_id == user.id
    ).all()
    restricted_ids = {r.ingredient_id for r in user_restrictions}

    user_feedbacks = db.query(Feedback).filter(Feedback.user_id == user.id).all()
    breakout_product_ids = {f.product_id for f in user_feedbacks if f.caused_breakout}

    def _matched_restricted_names(prod_ings: List[ProductIngredient]) -> List[str]:
        names: List[str] = []
        seen = set()
        for pi in prod_ings:
            if pi.ingredient_id in restricted_ids:
                label = (
                    pi.ingredient.inci_name
                    if (pi.ingredient and pi.ingredient.inci_name)
                    else f"ingredient #{pi.ingredient_id}"
                )
                if label not in seen:
                    seen.add(label)
                    names.append(label)
        return names

    target_ings = (
        db.query(ProductIngredient)
        .filter(ProductIngredient.product_id == target.id)
        .all()
    )
    target_restricted = _matched_restricted_names(target_ings)
    target_breakout = target.id in breakout_product_ids
    target_reasons: List[str] = []
    if not target.is_active:
        target_reasons.append("Product is currently unavailable/inactive in the catalog.")
    if target_restricted:
        target_reasons.append(f"Contains restricted ingredient(s): {', '.join(target_restricted)}.")
    if target_breakout:
        target_reasons.append("Previously reported as causing a breakout on your account.")

    if not target.is_active:
        target_status = "UNAVAILABLE"
    elif target_restricted and target_breakout:
        target_status = "RESTRICTED_AND_BREAKOUT"
    elif target_restricted:
        target_status = "RESTRICTED"
    elif target_breakout:
        target_status = "BREAKOUT_REPORTED"
    else:
        target_status = "ACTIVE_SAFE"

    category_name = target.category.name if target.category else None
    target_dto = _build_product_dto(target)

    # Sunscreen is strictly AM-only per existing routine rules
    if normalized_slot == "PM" and category_name and category_name.strip().lower() == "sunscreen":
        msg = "No PM alternative available: Sunscreen products are assigned to the AM routine only."
        return (
            ProductAlternativesResponseDto(
                targetProduct=target_dto,
                targetStatus=target_status,
                targetExclusionReasons=target_reasons,
                categoryName=category_name,
                slot=normalized_slot,
                userSkinType=user_skin_type,
                userBudgetLevel=user_budget,
                alternatives=[],
            ),
            msg,
        )

    # Same-category active alternatives excluding the target product itself
    same_cat_query = db.query(Product).filter(
        Product.is_active == True,
        Product.id != target.id,
    )
    if target.category_id is not None:
        same_cat_query = same_cat_query.filter(Product.category_id == target.category_id)
    same_cat_products = same_cat_query.all()

    excluded_by_restriction = 0
    excluded_by_breakout = 0
    excluded_by_budget = 0
    excluded_by_slot = 0
    ranked_alts: List[Tuple[Tuple[float, float, float], ProductAlternativeDto]] = []

    for prod in same_cat_products:
        prod_ings = (
            db.query(ProductIngredient)
            .filter(ProductIngredient.product_id == prod.id)
            .all()
        )
        matched_restricted = _matched_restricted_names(prod_ings)
        is_breakout = prod.id in breakout_product_ids

        if matched_restricted or is_breakout:
            if matched_restricted:
                excluded_by_restriction += 1
            if is_breakout:
                excluded_by_breakout += 1
            continue

        # Enforce user's INR budget tier using shared matches_budget() helper
        price_val = float(prod.price or 0.0)
        if not matches_budget(user_budget, price_val):
            excluded_by_budget += 1
            continue

        # Reuse existing Stage 2-5 scoring rules verbatim
        total_score = 0.0
        reasons: List[str] = [
            f"Same category: {category_name or 'Catalog'}",
            "Cleared against your restricted ingredients and breakout reports",
        ]

        suitability = (prod.skin_type_suitability or "").lower()
        if user_skin_type in suitability:
            total_score += SCORE_EXACT_SKIN_MATCH
            reasons.append(f"Formulated for {user_skin_type} skin")
        elif "all" in suitability:
            total_score += SCORE_UNIVERSAL_SKIN_MATCH
            reasons.append("Listed for all skin types")
        else:
            total_score += 5.0
            reasons.append(f"Not specifically listed for {user_skin_type} skin")

        concern_score = 0.0
        product_desc = (prod.description or "").lower()
        for user_concern in concerns_list:
            concern_matched = False
            if user_concern in product_desc:
                concern_matched = True
            else:
                for pi in prod_ings:
                    if pi.ingredient and pi.ingredient.function_description:
                        if user_concern in pi.ingredient.function_description.lower():
                            concern_matched = True
                            break
            if concern_matched:
                concern_score += SCORE_CONCERN_MATCH
                reasons.append(f"Matches profile concern: {user_concern}")
                if concern_score >= MAX_CONCERN_SCORE:
                    break
        total_score += concern_score

        max_comedogenic = 0
        max_irritancy = 0
        for pi in prod_ings:
            if pi.ingredient:
                if pi.ingredient.comedogenic_rating and pi.ingredient.comedogenic_rating > max_comedogenic:
                    max_comedogenic = pi.ingredient.comedogenic_rating
                if pi.ingredient.irritancy_rating and pi.ingredient.irritancy_rating > max_irritancy:
                    max_irritancy = pi.ingredient.irritancy_rating

        if max_comedogenic <= 1:
            total_score += SCORE_LOW_COMEDOGENIC
            reasons.append("Low comedogenic rating (<= 1)")
        elif max_comedogenic >= 4 and (user_skin_type == "oily" or "acne" in concerns_list):
            total_score += PENALTY_HIGH_COMEDOGENIC
            reasons.append("Contains higher comedogenic ingredient(s) (>= 4)")

        if max_irritancy <= 1 and sensitivity == "HIGH":
            total_score += SCORE_LOW_IRRITANCY
            reasons.append("Low irritancy rating (<= 1)")

        total_score += SCORE_BUDGET_MATCH
        if user_budget == "LOW":
            reasons.append(f"Within LOW INR budget (<= ₹{int(BUDGET_LOW_MAX_INR)})")
        elif user_budget == "MEDIUM":
            reasons.append(f"Within MEDIUM INR budget (<= ₹{int(BUDGET_MEDIUM_MAX_INR)})")
        elif user_budget == "HIGH":
            reasons.append("Matches HIGH/flexible INR budget")

        final_score = round(max(10.0, min(100.0, total_score)), 2)
        prod_dto = _build_product_dto(prod)

        slot_score: Optional[float] = None
        if normalized_slot is not None:
            is_am = normalized_slot == "AM"
            temp_item = RecommendationItemDto(
                id=None,
                product=prod_dto,
                rankOrder=1,
                matchScore=Decimal(str(final_score)),
                safetyStatus="SAFE",
                matchReason="",
                supportingFactors="",
            )
            slot_score = _slot_suitability_score(temp_item, is_am=is_am)
            if slot_score <= -60.0:
                excluded_by_slot += 1
                continue
            reasons.append(f"Compatible with {normalized_slot} routine slot")

        alt_dto = ProductAlternativeDto(
            product=prod_dto,
            matchScore=final_score,
            slotSuitabilityScore=slot_score,
            withinBudget=True,
            safetyStatus="SAFE",
            reasons=reasons,
        )
        rank_key = (
            final_score + (slot_score if slot_score is not None else 0.0),
            final_score,
            -price_val,
        )
        ranked_alts.append((rank_key, alt_dto))

    ranked_alts.sort(key=lambda pair: pair[0], reverse=True)
    selected = [pair[1] for pair in ranked_alts[: max(1, min(limit, 20))]]

    if selected:
        slot_note = f" for the {normalized_slot} slot" if normalized_slot else ""
        message = (
            f"Found {len(selected)} safe same-category alternative(s) in {category_name or 'Catalog'}"
            f"{slot_note} matching your {user_budget} INR budget."
        )
    else:
        reasons_parts: List[str] = []
        if not same_cat_products:
            reasons_parts.append(f"no other active products exist in {category_name or 'this category'}")
        if excluded_by_restriction:
            reasons_parts.append(f"{excluded_by_restriction} excluded by ingredient restrictions")
        if excluded_by_breakout:
            reasons_parts.append(f"{excluded_by_breakout} excluded by reported breakouts")
        if excluded_by_budget:
            reasons_parts.append(f"{excluded_by_budget} outside your {user_budget} INR budget")
        if excluded_by_slot and normalized_slot:
            reasons_parts.append(f"{excluded_by_slot} unsuitable for the {normalized_slot} slot")
        detail = "; ".join(reasons_parts) if reasons_parts else "no matching safe options"
        message = (
            f"No safe alternative is available in {category_name or 'this category'}"
            f"{f' for the {normalized_slot} slot' if normalized_slot else ''}: {detail}. "
            f"No unsafe fallback products were returned."
        )

    return (
        ProductAlternativesResponseDto(
            targetProduct=target_dto,
            targetStatus=target_status,
            targetExclusionReasons=target_reasons,
            categoryName=category_name,
            slot=normalized_slot,
            userSkinType=user_skin_type,
            userBudgetLevel=user_budget,
            alternatives=selected,
            excludedByRestrictionCount=excluded_by_restriction,
            excludedByBreakoutCount=excluded_by_breakout,
            excludedByBudgetCount=excluded_by_budget,
            excludedBySlotCount=excluded_by_slot,
        ),
        message,
    )
