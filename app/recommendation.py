from decimal import Decimal
from typing import List, Optional
from sqlalchemy.orm import Session

from app.models import (
    User,
    UserProfile,
    SkinProfile,
    IngredientRestriction,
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


def _build_routine_group(
    routine_name: str,
    description: str,
    ranked_items: List[RecommendationItemDto],
    is_am: bool,
) -> RoutineRecommendationDto:
    steps: List[RecommendationItemDto] = []
    target_categories = ["Cleanser", "Toner", "Serum", "Moisturizer"]
    if is_am:
        target_categories.append("Sunscreen")

    for cat_name in target_categories:
        for item in ranked_items:
            cat = item.product.category_name
            if cat and cat.strip().lower() == cat_name.lower():
                steps.append(item)
                break

    return RoutineRecommendationDto(
        routineName=routine_name,
        description=description,
        steps=steps,
    )


def generate_recommendations(db: Session, user_email: str) -> RecommendationResponseDto:
    user = db.query(User).filter(User.email == user_email.lower().strip()).first()
    if not user:
        raise ValueError("User not found")

    user_profile = db.query(UserProfile).filter(UserProfile.user_id == user.id).first()
    skin_profile = db.query(SkinProfile).filter(SkinProfile.user_id == user.id).first()

    user_skin_type = (
        skin_profile.self_reported_skin_type.lower().strip()
        if skin_profile and skin_profile.self_reported_skin_type
        else "normal"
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

    # 1. Fetch User Restricted Ingredients (Stage 1: Hard Safety Filter)
    user_restrictions = db.query(IngredientRestriction).filter(
        IngredientRestriction.user_id == user.id
    ).all()
    restricted_ids = {r.ingredient_id for r in user_restrictions}
    restricted_names = [r.ingredient.inci_name for r in user_restrictions if r.ingredient]

    # 2. Load active products
    all_products = db.query(Product).filter(Product.is_active == True).all()
    candidates = []

    for product in all_products:
        product_ingredients = (
            db.query(ProductIngredient)
            .filter(ProductIngredient.product_id == product.id)
            .all()
        )

        # Stage 1: HARD SAFETY FILTER
        contains_restricted = any(
            pi.ingredient_id in restricted_ids for pi in product_ingredients
        )
        if contains_restricted:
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

        # Stage 5: BUDGET MATCHING
        price_val = float(product.price)
        if user_budget == "LOW" and price_val < 20.0:
            total_score += SCORE_BUDGET_MATCH
            supporting_factors.append("Fits affordable budget preference")
        elif user_budget == "MEDIUM" and 12.0 <= price_val <= 45.0:
            total_score += SCORE_BUDGET_MATCH
            supporting_factors.append("Fits mid-range budget preference")
        elif user_budget == "HIGH" and price_val >= 35.0:
            total_score += SCORE_BUDGET_MATCH
            supporting_factors.append("Matches premium skincare preference")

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

    am_routine = _build_routine_group(
        "AM Morning Routine",
        "Daily daytime protective and hydrating routine",
        all_ranked_dtos,
        is_am=True,
    )
    pm_routine = _build_routine_group(
        "PM Evening Routine",
        "Nighttime restorative, cell renewal and barrier routine",
        all_ranked_dtos,
        is_am=False,
    )

    return RecommendationResponseDto(
        id=new_recommendation.id,
        status=new_recommendation.status,
        createdAt=new_recommendation.created_at,
        userSkinType=user_skin_type,
        userPrimaryConcerns=concerns_list,
        filteredOutAllergenicIngredients=restricted_names,
        allRankedProducts=all_ranked_dtos,
        amRoutine=am_routine,
        pmRoutine=pm_routine,
    )


def get_latest_recommendation(db: Session, user_email: str) -> RecommendationResponseDto:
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
        return generate_recommendations(db, user_email)

    items = (
        db.query(RecommendationItem)
        .filter(RecommendationItem.recommendation_id == rec.id)
        .order_by(RecommendationItem.rank_order.asc())
        .all()
    )

    all_ranked_dtos: List[RecommendationItemDto] = []
    for item in items:
        item_dto = RecommendationItemDto(
            id=item.id,
            product=_build_product_dto(item.product),
            rankOrder=item.rank_order,
            matchScore=Decimal(str(item.match_score)),
            safetyStatus=item.safety_status,
            matchReason=item.match_reason,
            supportingFactors=item.supporting_factors,
        )
        all_ranked_dtos.append(item_dto)

    skin_profile = db.query(SkinProfile).filter(SkinProfile.user_id == user.id).first()
    concerns_list: List[str] = []
    if skin_profile and skin_profile.primary_concerns:
        for c in skin_profile.primary_concerns.split(","):
            cleaned = c.strip().lower()
            if cleaned:
                concerns_list.append(cleaned)

    user_restrictions = db.query(IngredientRestriction).filter(
        IngredientRestriction.user_id == user.id
    ).all()
    restricted_names = [r.ingredient.inci_name for r in user_restrictions if r.ingredient]

    am_routine = _build_routine_group(
        "AM Morning Routine",
        "Daily daytime protective and hydrating routine",
        all_ranked_dtos,
        is_am=True,
    )
    pm_routine = _build_routine_group(
        "PM Evening Routine",
        "Nighttime restorative, cell renewal and barrier routine",
        all_ranked_dtos,
        is_am=False,
    )

    return RecommendationResponseDto(
        id=rec.id,
        status=rec.status,
        createdAt=rec.created_at,
        userSkinType=skin_profile.self_reported_skin_type if skin_profile else "normal",
        userPrimaryConcerns=concerns_list,
        filteredOutAllergenicIngredients=restricted_names,
        allRankedProducts=all_ranked_dtos,
        amRoutine=am_routine,
        pmRoutine=pm_routine,
    )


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
                createdAt=r.created_at.isoformat() if r.created_at else "",
                itemsCount=len(items),
                items=items
            )
        )
    return result
