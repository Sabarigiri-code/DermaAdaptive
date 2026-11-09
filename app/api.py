from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query, Header
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.db import get_db
from app.models import (
    User,
    UserProfile,
    SkinProfile,
    Ingredient,
    IngredientRestriction,
    ProductCategory,
    Product,
    ProductIngredient,
    SkinAnalysis,
    SkinFeature,
    EnvironmentContext,
    UsageLog,
    Feedback,
    ProgressRecord,
)
from app.schemas import (
    ApiResponse,
    UserProfileDto,
    SkinProfileDto,
    IngredientDto,
    AddRestrictionRequest,
    IngredientRestrictionDto,
    CategoryDto,
    ProductDto,
    ProductIngredientDetailDto,
    ProductDetailDto,
    RecommendationResponseDto,
    RecommendationHistoryItemDto,
    QualityCheckResult,
    FaceAnalysisResult,
    SkinFeatureItem,
    SkinAnalysisHistoryItemDto,
    ProgressSummaryDto,
    FeatureDeltaDto,
    EnvironmentContextDto,
    UsageLogRequest,
    UsageLogDto,
    FeedbackRequest,
    FeedbackDto,
    AdaptiveRecommendationResultDto,
)
from app.auth import get_current_user, decode_access_token
from app.recommendation import generate_recommendations, get_latest_recommendation, get_recommendation_history
from app.adaptive_engine import execute_adaptive_recommendation
from app.ai import check_image_quality, analyze_skin_features
from app.longitudinal import evaluate_feature_comparison, record_progress, get_user_progress_summary
from app.environment import record_current_environment, get_user_environment_history

router = APIRouter(prefix="/api")


# =============================================================
# 1. USER PROFILE APIS
# =============================================================
@router.get("/profile", response_model=ApiResponse[UserProfileDto], tags=["User Profile"])
def get_user_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if not profile:
        dto = UserProfileDto(budgetLevel="MEDIUM")
        return ApiResponse(success=True, message="User profile retrieved", data=dto)

    dto = UserProfileDto(
        id=profile.id,
        age=profile.age,
        gender=profile.gender,
        budgetLevel=profile.budget_level,
        locationCity=profile.location_city,
        locationLat=profile.location_lat,
        locationLng=profile.location_lng,
    )
    return ApiResponse(success=True, message="User profile retrieved", data=dto)


@router.put("/profile", response_model=ApiResponse[UserProfileDto], tags=["User Profile"])
def update_user_profile(
    request: UserProfileDto,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    profile.age = request.age
    profile.gender = request.gender
    if request.budget_level:
        profile.budget_level = request.budget_level.strip().upper()
    profile.location_city = request.location_city
    profile.location_lat = request.location_lat
    profile.location_lng = request.location_lng

    db.commit()
    db.refresh(profile)

    dto = UserProfileDto(
        id=profile.id,
        age=profile.age,
        gender=profile.gender,
        budgetLevel=profile.budget_level,
        locationCity=profile.location_city,
        locationLat=profile.location_lat,
        locationLng=profile.location_lng,
    )
    return ApiResponse(success=True, message="User profile updated successfully", data=dto)


# =============================================================
# 2. SKIN PROFILE APIS
# =============================================================
@router.get("/skin-profile", response_model=ApiResponse[SkinProfileDto], tags=["Skin Profile"])
def get_skin_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = db.query(SkinProfile).filter(SkinProfile.user_id == current_user.id).first()
    if not profile:
        dto = SkinProfileDto(
            selfReportedSkinType="normal",
            sensitivityLevel="MODERATE",
            primaryConcerns=""
        )
        return ApiResponse(success=True, message="Skin profile retrieved", data=dto)

    dto = SkinProfileDto(
        id=profile.id,
        selfReportedSkinType=profile.self_reported_skin_type,
        sensitivityLevel=profile.sensitivity_level,
        primaryConcerns=profile.primary_concerns,
    )
    return ApiResponse(success=True, message="Skin profile retrieved", data=dto)


@router.put("/skin-profile", response_model=ApiResponse[SkinProfileDto], tags=["Skin Profile"])
def update_skin_profile(
    request: SkinProfileDto,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    profile = db.query(SkinProfile).filter(SkinProfile.user_id == current_user.id).first()
    if not profile:
        profile = SkinProfile(user_id=current_user.id)
        db.add(profile)

    profile.self_reported_skin_type = request.self_reported_skin_type.strip().lower()
    if request.sensitivity_level:
        profile.sensitivity_level = request.sensitivity_level.strip().upper()
    profile.primary_concerns = request.primary_concerns

    db.commit()
    db.refresh(profile)

    dto = SkinProfileDto(
        id=profile.id,
        selfReportedSkinType=profile.self_reported_skin_type,
        sensitivityLevel=profile.sensitivity_level,
        primaryConcerns=profile.primary_concerns,
    )
    return ApiResponse(success=True, message="Skin profile updated successfully", data=dto)


# =============================================================
# 3. RESTRICTIONS APIS
# =============================================================
@router.get("/restrictions", response_model=ApiResponse[List[IngredientRestrictionDto]], tags=["Restrictions"])
def get_restrictions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    restrictions = (
        db.query(IngredientRestriction)
        .filter(IngredientRestriction.user_id == current_user.id)
        .all()
    )
    dtos = [
        IngredientRestrictionDto(
            id=r.id,
            ingredientId=r.ingredient_id,
            ingredientInciName=r.ingredient.inci_name if r.ingredient else "",
            ingredientCommonName=r.ingredient.common_name if r.ingredient else "",
            comedogenicRating=r.ingredient.comedogenic_rating if r.ingredient else 0,
            irritancyRating=r.ingredient.irritancy_rating if r.ingredient else 0,
            reason=r.reason,
        )
        for r in restrictions
    ]
    return ApiResponse(success=True, message="User restrictions retrieved", data=dtos)


@router.post(
    "/restrictions",
    response_model=ApiResponse[IngredientRestrictionDto],
    status_code=status.HTTP_201_CREATED,
    tags=["Restrictions"]
)
def add_restriction(
    request: AddRestrictionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    ingredient = db.query(Ingredient).filter(Ingredient.id == request.ingredient_id).first()
    if not ingredient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ingredient not found with ID: {request.ingredient_id}"
        )

    existing = db.query(IngredientRestriction).filter(
        IngredientRestriction.user_id == current_user.id,
        IngredientRestriction.ingredient_id == request.ingredient_id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This ingredient is already in your restriction list."
        )

    restriction = IngredientRestriction(
        user_id=current_user.id,
        ingredient_id=request.ingredient_id,
        reason=request.reason
    )
    db.add(restriction)
    db.commit()
    db.refresh(restriction)

    dto = IngredientRestrictionDto(
        id=restriction.id,
        ingredientId=ingredient.id,
        ingredientInciName=ingredient.inci_name,
        ingredientCommonName=ingredient.common_name,
        comedogenicRating=ingredient.comedogenic_rating,
        irritancyRating=ingredient.irritancy_rating,
        reason=restriction.reason,
    )
    return ApiResponse(success=True, message="Ingredient added to restriction list", data=dto)


@router.delete("/restrictions/{id}", response_model=ApiResponse[str], tags=["Restrictions"])
def remove_restriction(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    restriction = db.query(IngredientRestriction).filter(
        IngredientRestriction.id == id
    ).first()
    if not restriction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Restriction not found"
        )

    if restriction.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not own this restriction"
        )

    db.delete(restriction)
    db.commit()
    return ApiResponse(
        success=True,
        message="Restriction removed successfully",
        data=f"Removed ID: {id}"
    )


# =============================================================
# 4. PRODUCT APIS
# =============================================================
@router.get("/categories", response_model=ApiResponse[List[CategoryDto]], tags=["Products"])
def get_categories(db: Session = Depends(get_db)):
    categories = db.query(ProductCategory).order_by(ProductCategory.step_order.asc()).all()
    dtos = [
        CategoryDto(
            id=c.id,
            name=c.name,
            stepOrder=c.step_order,
            description=c.description
        )
        for c in categories
    ]
    return ApiResponse(success=True, message="Categories retrieved", data=dtos)


@router.get("/products", response_model=ApiResponse[List[ProductDto]], tags=["Products"])
def get_products(
    categoryId: Optional[int] = Query(None, alias="categoryId"),
    skinType: Optional[str] = Query(None, alias="skinType"),
    db: Session = Depends(get_db)
):
    query = db.query(Product).filter(Product.is_active == True)

    if categoryId is not None:
        query = query.filter(Product.category_id == categoryId)

    products = query.all()
    dtos: List[ProductDto] = []

    for p in products:
        if skinType and skinType.strip() and not skinType.strip().lower() == "all":
            suitability = p.skin_type_suitability.lower()
            target = skinType.strip().lower()
            if "all" not in suitability and target not in suitability:
                continue

        dto = ProductDto(
            id=p.id,
            name=p.name,
            brand=p.brand,
            categoryId=p.category.id if p.category else None,
            categoryName=p.category.name if p.category else None,
            stepOrder=p.category.step_order if p.category else 1,
            skinTypeSuitability=p.skin_type_suitability,
            price=Decimal(str(p.price)),
            description=p.description,
            usageInstructions=p.usage_instructions,
            imageUrl=p.image_url,
        )
        dtos.append(dto)

    return ApiResponse(success=True, message="Products retrieved", data=dtos)


@router.get("/products/{id}", response_model=ApiResponse[ProductDetailDto], tags=["Products"])
def get_product_details(id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == id).first()
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product not found with ID: {id}"
        )

    product_dto = ProductDto(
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

    mappings = (
        db.query(ProductIngredient)
        .filter(ProductIngredient.product_id == product.id)
        .all()
    )

    ingredients: List[ProductIngredientDetailDto] = []
    for m in mappings:
        ing = m.ingredient
        if ing:
            ingredients.append(
                ProductIngredientDetailDto(
                    ingredientId=ing.id,
                    inciName=ing.inci_name,
                    commonName=ing.common_name,
                    functionDescription=ing.function_description,
                    comedogenicRating=ing.comedogenic_rating or 0,
                    irritancyRating=ing.irritancy_rating or 0,
                    keyIngredient=bool(m.is_key_ingredient),
                )
            )

    detail_dto = ProductDetailDto(product=product_dto, ingredients=ingredients)
    return ApiResponse(success=True, message="Product details retrieved", data=detail_dto)


@router.get("/ingredients", response_model=ApiResponse[List[IngredientDto]], tags=["Products"])
def search_ingredients(
    query: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    db_query = db.query(Ingredient).filter(Ingredient.is_active == True)
    if query and query.strip():
        q = f"%{query.strip()}%"
        db_query = db_query.filter(
            or_(Ingredient.common_name.ilike(q), Ingredient.inci_name.ilike(q))
        )

    ingredients = db_query.all()
    dtos = [
        IngredientDto(
            id=i.id,
            inciName=i.inci_name,
            commonName=i.common_name,
            functionDescription=i.function_description,
            comedogenicRating=i.comedogenic_rating or 0,
            irritancyRating=i.irritancy_rating or 0,
        )
        for i in ingredients
    ]
    return ApiResponse(success=True, message="Ingredients retrieved", data=dtos)


# =============================================================
# 5. RECOMMENDATION APIS (with History)
# =============================================================
@router.post("/recommendations/generate", response_model=ApiResponse[RecommendationResponseDto], tags=["Recommendations"])
def generate_user_recommendations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        dto = generate_recommendations(db, current_user.email)
        return ApiResponse(success=True, message="Recommendations generated successfully", data=dto)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/recommendations/latest", response_model=ApiResponse[RecommendationResponseDto], tags=["Recommendations"])
def get_user_latest_recommendation(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        dto = get_latest_recommendation(db, current_user.email)
        return ApiResponse(success=True, message="Latest recommendations retrieved", data=dto)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/recommendations/history", response_model=ApiResponse[List[RecommendationHistoryItemDto]], tags=["Recommendations"])
def get_user_recommendations_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    history = get_recommendation_history(db, current_user.id)
    return ApiResponse(success=True, message="Recommendation history retrieved", data=history)


@router.post("/recommendations/adaptive", response_model=ApiResponse[AdaptiveRecommendationResultDto], tags=["Recommendations"])
def run_adaptive_recommendation(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Executes the Reliability-Gated Longitudinal Adaptive Recommendation Algorithm.
    Fuses multi-modal evidence across current CV, longitudinal trajectory, real-time
    environmental context, usage adherence, and user feedback with explicit reliability gating.
    """
    try:
        result = execute_adaptive_recommendation(db, current_user.email)
        return ApiResponse(
            success=True,
            message=f"Adaptive recommendation executed: {result.adaptation_level} (Reliability: {result.reliability_score:.2f})",
            data=result
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


# =============================================================
# 6. AI FACIAL ANALYSIS APIS
# =============================================================
@router.post("/quality-check", response_model=QualityCheckResult, tags=["AI Analysis"])
async def quality_check_endpoint(file: UploadFile = File(...)):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image.")

    image_bytes = await file.read()
    result = check_image_quality(image_bytes)

    return QualityCheckResult(
        is_valid=result["is_valid"],
        blur_score=result["blur_score"],
        brightness_score=result["brightness_score"],
        face_detected=result["face_detected"],
        message=result["message"],
    )


@router.post("/analyze-face", response_model=FaceAnalysisResult, tags=["AI Analysis"])
async def analyze_face_endpoint(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(None)
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image.")

    image_bytes = await file.read()
    result = analyze_skin_features(image_bytes)

    if result["success"]:
        try:
            user_id = None
            if authorization and authorization.startswith("Bearer "):
                token = authorization.split(" ")[1]
                email = decode_access_token(token)
                if email:
                    user = db.query(User).filter(User.email == email).first()
                    if user:
                        user_id = user.id

            if user_id:
                # Find previous analysis to determine if this is follow-up
                prev_analysis = (
                    db.query(SkinAnalysis)
                    .filter(SkinAnalysis.user_id == user_id)
                    .order_by(SkinAnalysis.created_at.desc())
                    .first()
                )

                analysis = SkinAnalysis(
                    user_id=user_id,
                    image_file_path="uploads/in-memory",
                    quality_score=Decimal(str(result["image_quality_score"])),
                    detected_skin_type=result["skin_type"],
                    model_version=result["model_version"],
                    is_follow_up=bool(prev_analysis),
                    notes=",".join(result["detected_concerns"])
                )
                db.add(analysis)
                db.flush()

                for feat in result["features"]:
                    feature_rec = SkinFeature(
                        skin_analysis_id=analysis.id,
                        feature_name=feat["feature_name"],
                        feature_value=Decimal(str(feat["value"])),
                        confidence=Decimal(str(feat["confidence"])),
                    )
                    db.add(feature_rec)

                # If a previous analysis exists, record longitudinal progress
                if prev_analysis:
                    record_progress(db, user_id, prev_analysis, analysis)

                db.commit()
        except Exception:
            db.rollback()

    return FaceAnalysisResult(
        success=result["success"],
        image_quality_score=result["image_quality_score"],
        skin_type=result["skin_type"],
        features=result["features"],
        detected_concerns=result["detected_concerns"],
        model_version=result["model_version"],
        analysis_timestamp=result["analysis_timestamp"],
        message=result["message"],
    )


# =============================================================
# 7. LONGITUDINAL ANALYSIS HISTORY & PROGRESS APIS
# =============================================================
@router.get("/analyses/history", response_model=ApiResponse[List[SkinAnalysisHistoryItemDto]], tags=["Longitudinal Tracking"])
def get_analyses_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve chronological skin analyses for the authenticated user (newest first)."""
    analyses = (
        db.query(SkinAnalysis)
        .filter(SkinAnalysis.user_id == current_user.id)
        .order_by(SkinAnalysis.created_at.desc())
        .all()
    )

    result = []
    for a in analyses:
        feats = [
            SkinFeatureItem(
                feature_name=f.feature_name,
                value=float(f.feature_value),
                confidence=float(f.confidence)
            )
            for f in a.features
        ]
        result.append(
            SkinAnalysisHistoryItemDto(
                id=a.id,
                qualityScore=float(a.quality_score),
                detectedSkinType=a.detected_skin_type,
                modelVersion=a.model_version,
                concerns=a.notes.split(",") if a.notes else [],
                createdAt=a.created_at.isoformat() if a.created_at else "",
                features=feats
            )
        )
    return ApiResponse(success=True, message="Analysis history retrieved", data=result)


@router.get("/analyses/{analysis_id}", response_model=ApiResponse[SkinAnalysisHistoryItemDto], tags=["Longitudinal Tracking"])
def get_single_analysis(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve details for a single skin analysis with ownership enforcement."""
    analysis = db.query(SkinAnalysis).filter(SkinAnalysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=404, detail="Analysis record not found")

    if analysis.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied: You do not own this analysis")

    feats = [
        SkinFeatureItem(
            feature_name=f.feature_name,
            value=float(f.feature_value),
            confidence=float(f.confidence)
        )
        for f in analysis.features
    ]

    dto = SkinAnalysisHistoryItemDto(
        id=analysis.id,
        qualityScore=float(analysis.quality_score),
        detectedSkinType=analysis.detected_skin_type,
        modelVersion=analysis.model_version,
        concerns=analysis.notes.split(",") if analysis.notes else [],
        createdAt=analysis.created_at.isoformat() if analysis.created_at else "",
        features=feats
    )
    return ApiResponse(success=True, message="Analysis retrieved", data=dto)


@router.get("/progress", response_model=ApiResponse[ProgressSummaryDto], tags=["Longitudinal Tracking"])
def get_longitudinal_progress(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get baseline vs current skin feature progress evaluation."""
    summary = get_user_progress_summary(db, current_user.id)
    dto = ProgressSummaryDto(
        hasData=summary.get("has_data", False),
        analysisCount=summary.get("analysis_count", 0),
        baselineAnalysisId=summary.get("baseline_analysis_id"),
        baselineDate=summary.get("baseline_date"),
        latestAnalysisId=summary.get("latest_analysis_id"),
        latestDate=summary.get("latest_date"),
        daysElapsed=summary.get("days_elapsed", 0),
        deltas=[
            FeatureDeltaDto(
                featureName=d["feature_name"],
                baselineValue=d["baseline_value"],
                currentValue=d["current_value"],
                delta=d["delta"],
                direction=d["direction"]
            )
            for d in summary.get("deltas", [])
        ],
        overallStatus=summary.get("overall_status", "baseline_established"),
        message=summary.get("message", ""),
        historyPoints=summary.get("history_points", [])
    )
    return ApiResponse(success=True, message="Progress summary retrieved", data=dto)


@router.get("/progress/history", response_model=ApiResponse[List[dict]], tags=["Longitudinal Tracking"])
def get_progress_records_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get chronological progress evaluation records."""
    records = (
        db.query(ProgressRecord)
        .filter(ProgressRecord.user_id == current_user.id)
        .order_by(ProgressRecord.recorded_at.desc())
        .all()
    )
    data = [
        {
            "id": r.id,
            "previous_analysis_id": r.previous_analysis_id,
            "current_analysis_id": r.current_analysis_id,
            "days_elapsed": r.days_elapsed,
            "overall_status": r.overall_progress_status,
            "evaluation_notes": r.evaluation_notes,
            "recorded_at": r.recorded_at.isoformat() if r.recorded_at else None
        }
        for r in records
    ]
    return ApiResponse(success=True, message="Progress records retrieved", data=data)


# =============================================================
# 8. ENVIRONMENT CONTEXT APIS
# =============================================================
@router.get("/environment/current", response_model=ApiResponse[EnvironmentContextDto], tags=["Environment Context"])
def get_current_environment(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Acquires live environmental indicators (Open-Meteo) for user's configured location and saves context."""
    env = record_current_environment(db, current_user)
    dto = EnvironmentContextDto(
        id=env["id"],
        location=env["location"],
        temperature=env["temperature"],
        humidity=env["humidity"],
        uvIndex=env["uv_index"],
        airQualityIndex=env["air_quality_index"],
        weatherCondition=env["weather_condition"],
        recordedAt=env["recorded_at"],
        isLive=env["is_live"],
        source=env["source"]
    )
    return ApiResponse(success=True, message="Current environmental context recorded", data=dto)


@router.get("/environment/history", response_model=ApiResponse[List[dict]], tags=["Environment Context"])
def get_environment_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve historical environmental records for user."""
    history = get_user_environment_history(db, current_user.id)
    return ApiResponse(success=True, message="Environment history retrieved", data=history)


# =============================================================
# 9. PRODUCT USAGE LOGGING APIS
# =============================================================
@router.post("/usage", response_model=ApiResponse[UsageLogDto], status_code=status.HTTP_201_CREATED, tags=["Product Usage"])
def log_product_usage(
    request: UsageLogRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Log an instance of applying a product in morning or evening routine."""
    product = db.query(Product).filter(Product.id == request.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    log_entry = UsageLog(
        user_id=current_user.id,
        product_id=request.product_id,
        routine_id=request.routine_id,
        log_date=request.log_date,
        time_of_day=request.time_of_day.upper().strip(),
        notes=request.notes
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)

    dto = UsageLogDto(
        id=log_entry.id,
        productId=product.id,
        productName=product.name,
        routineId=log_entry.routine_id,
        logDate=log_entry.log_date.isoformat(),
        timeOfDay=log_entry.time_of_day,
        notes=log_entry.notes,
        createdAt=log_entry.created_at.isoformat() if log_entry.created_at else ""
    )
    return ApiResponse(success=True, message="Product usage logged successfully", data=dto)


@router.get("/usage/history", response_model=ApiResponse[List[UsageLogDto]], tags=["Product Usage"])
def get_usage_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get chronological product usage logs for authenticated user."""
    logs = (
        db.query(UsageLog)
        .filter(UsageLog.user_id == current_user.id)
        .order_by(UsageLog.created_at.desc())
        .limit(50)
        .all()
    )

    data = [
        UsageLogDto(
            id=l.id,
            productId=l.product_id,
            productName=l.product.name if l.product else "Skincare Product",
            routineId=l.routine_id,
            logDate=l.log_date.isoformat(),
            timeOfDay=l.time_of_day,
            notes=l.notes,
            createdAt=l.created_at.isoformat() if l.created_at else ""
        )
        for l in logs
    ]
    return ApiResponse(success=True, message="Usage history retrieved", data=data)


# =============================================================
# 10. USER FEEDBACK APIS
# =============================================================
@router.post("/feedback", response_model=ApiResponse[FeedbackDto], status_code=status.HTTP_201_CREATED, tags=["User Feedback"])
def submit_feedback(
    request: FeedbackRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Submit rating, observed effect, and adverse response feedback for a product."""
    product = db.query(Product).filter(Product.id == request.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    fb = Feedback(
        user_id=current_user.id,
        product_id=request.product_id,
        rating=request.rating,
        effect_observed=request.effect_observed,
        caused_breakout=request.caused_breakout,
        comments=request.comments
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)

    dto = FeedbackDto(
        id=fb.id,
        productId=product.id,
        productName=product.name,
        rating=fb.rating,
        effectObserved=fb.effect_observed,
        causedBreakout=fb.caused_breakout,
        comments=fb.comments,
        feedbackDate=fb.feedback_date.isoformat() if fb.feedback_date else ""
    )
    return ApiResponse(success=True, message="Feedback recorded successfully", data=dto)


@router.get("/feedback/history", response_model=ApiResponse[List[FeedbackDto]], tags=["User Feedback"])
def get_feedback_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get all submitted product feedback for authenticated user."""
    feedbacks = (
        db.query(Feedback)
        .filter(Feedback.user_id == current_user.id)
        .order_by(Feedback.feedback_date.desc())
        .all()
    )

    data = [
        FeedbackDto(
            id=f.id,
            productId=f.product_id,
            productName=f.product.name if f.product else "Product",
            rating=f.rating,
            effectObserved=f.effect_observed,
            causedBreakout=bool(f.caused_breakout),
            comments=f.comments,
            feedbackDate=f.feedback_date.isoformat() if f.feedback_date else ""
        )
        for f in feedbacks
    ]
    return ApiResponse(success=True, message="Feedback history retrieved", data=data)
