from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query, Header
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.db import get_db
from app.models import (
    utc_iso,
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
    Recommendation,
    Routine,
    RoutineItem,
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
    DeleteAnalysisPhotoResponseDto,
    ProgressSummaryDto,
    FeatureDeltaDto,
    EnvironmentContextDto,
    EnvironmentLocationRequest,
    UsageLogRequest,
    UsageLogDto,
    FeedbackRequest,
    FeedbackDto,
    AdaptiveRecommendationResultDto,
    SaveRoutineRequest,
    RoutineItemDto,
    RoutineDto,
    LogRoutineUsedRequest,
    LogRoutineUsedResponseDto,
    ReplaceRoutineItemRequest,
    ProductAlternativeDto,
    ProductAlternativesResponseDto,
)
from app.auth import get_current_user, decode_access_token
from app.recommendation import (
    generate_recommendations,
    generate_recommendations_with_message,
    get_latest_recommendation,
    get_latest_recommendation_with_message,
    get_recommendation_history,
    find_safe_alternatives,
)
from app.adaptive_engine import execute_adaptive_recommendation
from app.ai import check_image_quality, analyze_skin_features
from app.longitudinal import (
    evaluate_feature_comparison,
    record_progress,
    get_user_progress_summary,
    get_upload_dir,
    resolve_safe_upload_path,
    get_analysis_photo_status,
)
from app.environment import (
    record_current_environment,
    record_environment_for_approximate_location,
    get_user_environment_history,
)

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


@router.get("/products/{id}/alternatives", response_model=ApiResponse[ProductAlternativesResponseDto], tags=["Products"])
def get_safe_product_alternatives(
    id: int,
    slot: Optional[str] = Query(None, description="Optional AM or PM slot filter"),
    limit: int = Query(5, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Find safe same-category alternatives using existing safety, profile, INR budget, and AM/PM rules."""
    try:
        dto, msg = find_safe_alternatives(
            db=db,
            user_email=current_user.email,
            product_id=id,
            slot=slot,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if dto is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=msg)

    return ApiResponse(success=True, message=msg, data=dto)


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
        dto, message = generate_recommendations_with_message(db, current_user.email)
        return ApiResponse(success=True, message=message, data=dto)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.get("/recommendations/latest", response_model=ApiResponse[Optional[RecommendationResponseDto]], tags=["Recommendations"])
def get_user_latest_recommendation(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        dto, message = get_latest_recommendation_with_message(db, current_user.email)
        return ApiResponse(success=True, message=message, data=dto)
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
async def quality_check_endpoint(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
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
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image.")

    image_bytes = await file.read()
    result = analyze_skin_features(image_bytes)

    if result["success"]:
        try:
            user_id = current_user.id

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

            # Flush features and reload analysis timestamps from DB so naive/aware
            # datetimes match prev_analysis before record_progress computes days_elapsed.
            db.flush()
            db.refresh(analysis)

            # If a previous analysis exists, record longitudinal progress
            if prev_analysis:
                record_progress(db, user_id, prev_analysis, analysis)

            db.commit()
        except Exception:
            db.rollback()

    return FaceAnalysisResult(
        success=result["success"],
        image_quality_score=result["image_quality_score"],
        image_quality_label=result.get("image_quality_label"),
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
        has_photo, photo_status = get_analysis_photo_status(a.image_file_path)
        result.append(
            SkinAnalysisHistoryItemDto(
                id=a.id,
                qualityScore=float(a.quality_score),
                detectedSkinType=a.detected_skin_type,
                modelVersion=a.model_version,
                concerns=a.notes.split(",") if a.notes else [],
                createdAt=utc_iso(a.created_at),
                features=feats,
                hasPhoto=has_photo,
                photoStatus=photo_status,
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

    has_photo, photo_status = get_analysis_photo_status(analysis.image_file_path)
    dto = SkinAnalysisHistoryItemDto(
        id=analysis.id,
        qualityScore=float(analysis.quality_score),
        detectedSkinType=analysis.detected_skin_type,
        modelVersion=analysis.model_version,
        concerns=analysis.notes.split(",") if analysis.notes else [],
        createdAt=utc_iso(analysis.created_at),
        features=feats,
        hasPhoto=has_photo,
        photoStatus=photo_status,
    )
    return ApiResponse(success=True, message="Analysis retrieved", data=dto)


@router.delete(
    "/analyses/{analysis_id}/photo",
    response_model=ApiResponse[DeleteAnalysisPhotoResponseDto],
    tags=["Longitudinal Tracking"],
)
def delete_analysis_photo(
    analysis_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Delete an uploaded facial photo file inside the configured upload directory
    and clear its stored path while preserving analysis metrics, progress records,
    and recommendation history.
    """
    analysis = db.query(SkinAnalysis).filter(SkinAnalysis.id == analysis_id).first()
    if not analysis:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis record not found")

    if analysis.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not own this analysis",
        )

    raw_path = (analysis.image_file_path or "").strip()

    if not raw_path:
        dto = DeleteAnalysisPhotoResponseDto(
            analysisId=analysis.id,
            status="already_cleared",
            fileDeleted=False,
            pathCleared=False,
        )
        return ApiResponse(
            success=True,
            message="No stored photo path remains for this analysis. All analysis metrics, progress records, and recommendations are preserved.",
            data=dto,
        )

    if raw_path.lower() == "uploads/in-memory":
        analysis.image_file_path = ""
        db.commit()
        dto = DeleteAnalysisPhotoResponseDto(
            analysisId=analysis.id,
            status="in_memory_only",
            fileDeleted=False,
            pathCleared=True,
        )
        return ApiResponse(
            success=True,
            message="This analysis was processed in memory with no photo file stored on disk. Stored path cleared; all analysis metrics, progress records, and recommendations are preserved.",
            data=dto,
        )

    upload_dir = get_upload_dir()
    safe_path = resolve_safe_upload_path(raw_path, upload_dir=upload_dir)
    if safe_path is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refused to delete photo path outside the configured upload directory.",
        )

    file_deleted = False
    if safe_path.exists():
        if not safe_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Stored photo path does not refer to a regular file.",
            )
        safe_path.unlink()
        file_deleted = True
        op_status = "deleted"
        msg = "Uploaded facial photo deleted and stored path cleared. Analysis metrics, progress records, and recommendation history are preserved."
    else:
        op_status = "missing"
        msg = "Photo file was already missing on disk; stored path cleared. Analysis metrics, progress records, and recommendation history are preserved."

    analysis.image_file_path = ""
    db.commit()

    dto = DeleteAnalysisPhotoResponseDto(
        analysisId=analysis.id,
        status=op_status,
        fileDeleted=file_deleted,
        pathCleared=True,
    )
    return ApiResponse(success=True, message=msg, data=dto)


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
            "recorded_at": utc_iso(r.recorded_at) or None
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
        source=env["source"],
        timezone=env.get("timezone"),
    )
    return ApiResponse(success=True, message="Current environmental context recorded", data=dto)


@router.post("/environment/by-location", response_model=ApiResponse[EnvironmentContextDto], tags=["Environment Context"])
def get_environment_by_approximate_location(
    payload: EnvironmentLocationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Fetches Open-Meteo weather/UV/AQI using approximate browser coordinates
    (rounded to 2 decimal places). Coordinates are never stored or logged.
    """
    try:
        env = record_environment_for_approximate_location(
            db, current_user, payload.latitude, payload.longitude
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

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
        source=env["source"],
        timezone=env.get("timezone"),
    )
    return ApiResponse(success=True, message="Approximate location environmental context recorded", data=dto)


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
        createdAt=utc_iso(log_entry.created_at)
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
            createdAt=utc_iso(l.created_at)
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
        feedbackDate=utc_iso(fb.feedback_date)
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
            feedbackDate=utc_iso(f.feedback_date)
        )
        for f in feedbacks
    ]
    return ApiResponse(success=True, message="Feedback history retrieved", data=data)


# =============================================================
# 11. SAVED ROUTINES & ONE-CLICK LOGGING (existing Routine/RoutineItem)
# =============================================================
def _serialize_routine(routine: Routine) -> RoutineDto:
    ordered_items = sorted(routine.items or [], key=lambda ri: (ri.order_index or 0, ri.id or 0))
    item_dtos = [
        RoutineItemDto(
            id=ri.id,
            productId=ri.product_id,
            productName=ri.product.name if ri.product else f"Product #{ri.product_id}",
            brand=ri.product.brand if ri.product else None,
            categoryName=(ri.product.category.name if (ri.product and ri.product.category) else None),
            orderIndex=ri.order_index,
            instructions=ri.instructions,
        )
        for ri in ordered_items
    ]
    return RoutineDto(
        id=routine.id,
        name=routine.name,
        routineType=routine.routine_type,
        isActive=bool(routine.is_active),
        createdAt=utc_iso(routine.created_at),
        updatedAt=utc_iso(routine.updated_at),
        items=item_dtos,
    )


@router.post("/routines", response_model=ApiResponse[RoutineDto], status_code=status.HTTP_201_CREATED, tags=["Saved Routines"])
def save_routine(
    request: SaveRoutineRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Save the user's current AM or PM routine into existing Routine/RoutineItem tables."""
    slot = (request.routine_type or "").strip().upper()
    if slot not in {"AM", "PM"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="routineType must be 'AM' or 'PM'.",
        )

    if request.recommendation_id is not None:
        rec_row = db.query(Recommendation).filter(Recommendation.id == request.recommendation_id).first()
        if not rec_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation not found.")
        if rec_row.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not own this recommendation.",
            )

    products_to_save: List[Product] = []
    if request.product_ids is not None:
        seen_ids = set()
        for pid in request.product_ids:
            if pid in seen_ids:
                continue
            seen_ids.add(pid)
            prod = db.query(Product).filter(Product.id == pid).first()
            if not prod:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Product not found with ID: {pid}",
                )
            products_to_save.append(prod)
    else:
        latest_dto, _ = get_latest_recommendation_with_message(db, current_user.email)
        if not latest_dto:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active recommendation found. Generate a routine first.",
            )
        slot_group = latest_dto.am_routine if slot == "AM" else latest_dto.pm_routine
        slot_steps = slot_group.steps if slot_group else []
        seen_ids = set()
        for step in slot_steps:
            pid = step.product.id
            if pid in seen_ids:
                continue
            seen_ids.add(pid)
            prod = db.query(Product).filter(Product.id == pid).first()
            if prod:
                products_to_save.append(prod)

    if not products_to_save:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No safe {slot} products available to save in this routine.",
        )

    clean_name = (request.name or "").strip() or (
        "Saved Morning (AM) Routine" if slot == "AM" else "Saved Evening (PM) Routine"
    )
    clean_name = clean_name[:100]

    routine = Routine(
        user_id=current_user.id,
        name=clean_name,
        routine_type=slot,
        is_active=True,
    )
    db.add(routine)
    db.flush()

    for idx, prod in enumerate(products_to_save, start=1):
        db.add(
            RoutineItem(
                routine_id=routine.id,
                product_id=prod.id,
                order_index=idx,
                instructions=(prod.usage_instructions or None),
            )
        )

    db.commit()
    db.refresh(routine)
    return ApiResponse(
        success=True,
        message=f"Saved {slot} routine '{routine.name}' with {len(products_to_save)} product(s).",
        data=_serialize_routine(routine),
    )


@router.get("/routines", response_model=ApiResponse[List[RoutineDto]], tags=["Saved Routines"])
def list_saved_routines(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List saved routines belonging only to the authenticated user (newest first)."""
    routines = (
        db.query(Routine)
        .filter(Routine.user_id == current_user.id, Routine.is_active == True)
        .order_by(Routine.created_at.desc(), Routine.id.desc())
        .all()
    )
    return ApiResponse(
        success=True,
        message="Saved routines retrieved",
        data=[_serialize_routine(r) for r in routines],
    )


@router.get("/routines/{routine_id}", response_model=ApiResponse[RoutineDto], tags=["Saved Routines"])
def get_saved_routine(
    routine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve a single saved routine with strict ownership enforcement."""
    routine = db.query(Routine).filter(Routine.id == routine_id).first()
    if not routine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Routine not found.")
    if routine.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not own this routine.",
        )
    return ApiResponse(success=True, message="Saved routine retrieved", data=_serialize_routine(routine))


@router.delete("/routines/{routine_id}", response_model=ApiResponse[str], tags=["Saved Routines"])
def delete_saved_routine(
    routine_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a saved routine belonging to the authenticated user without removing usage history."""
    routine = db.query(Routine).filter(Routine.id == routine_id).first()
    if not routine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Routine not found.")
    if routine.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not own this routine.",
        )
    db.delete(routine)
    db.commit()
    return ApiResponse(success=True, message="Saved routine deleted.", data=f"Removed ID: {routine_id}")


@router.patch("/routines/{routine_id}/replace-item", response_model=ApiResponse[RoutineDto], tags=["Saved Routines"])
def replace_saved_routine_item(
    routine_id: int,
    request: ReplaceRoutineItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explicitly replace one product in a user's saved routine with a safe chosen alternative."""
    routine = db.query(Routine).filter(Routine.id == routine_id).first()
    if not routine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Routine not found.")
    if routine.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not own this routine.",
        )

    item = (
        db.query(RoutineItem)
        .filter(
            RoutineItem.routine_id == routine.id,
            RoutineItem.product_id == request.old_product_id,
        )
        .first()
    )
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original product was not found in this saved routine.",
        )

    new_prod = db.query(Product).filter(Product.id == request.new_product_id).first()
    if not new_prod or not new_prod.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected alternative product is unavailable or inactive.",
        )

    # Re-verify safety for the authenticated user before applying any swap
    restricted_ids = {
        r.ingredient_id
        for r in db.query(IngredientRestriction).filter(IngredientRestriction.user_id == current_user.id).all()
    }
    new_prod_ings = db.query(ProductIngredient).filter(ProductIngredient.product_id == new_prod.id).all()
    if any(pi.ingredient_id in restricted_ids for pi in new_prod_ings):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot apply replacement: selected product contains a restricted ingredient.",
        )
    has_breakout = (
        db.query(Feedback)
        .filter(
            Feedback.user_id == current_user.id,
            Feedback.product_id == new_prod.id,
            Feedback.caused_breakout == True,
        )
        .first()
        is not None
    )
    if has_breakout:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot apply replacement: selected product has a reported breakout on your account.",
        )

    duplicate = (
        db.query(RoutineItem)
        .filter(
            RoutineItem.routine_id == routine.id,
            RoutineItem.product_id == new_prod.id,
        )
        .first()
    )
    if duplicate and duplicate.id != item.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected alternative product is already in this saved routine.",
        )

    item.product_id = new_prod.id
    item.instructions = new_prod.usage_instructions or None
    routine.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(routine)
    return ApiResponse(
        success=True,
        message=f"Replaced product with '{new_prod.name}' in saved {routine.routine_type} routine '{routine.name}'.",
        data=_serialize_routine(routine),
    )


@router.post("/routines/{routine_id}/log-used", response_model=ApiResponse[LogRoutineUsedResponseDto], tags=["Saved Routines"])
def log_saved_routine_used(
    routine_id: int,
    request: Optional[LogRoutineUsedRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Log every product in a saved routine as used for the given date and AM/PM slot.
    Safe against accidental double-clicks/retries: skips products already logged for
    the same (user, routine, log_date, time_of_day).
    """
    routine = db.query(Routine).filter(Routine.id == routine_id).first()
    if not routine:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Routine not found.")
    if routine.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: You do not own this routine.",
        )

    ordered_items = sorted(routine.items or [], key=lambda ri: (ri.order_index or 0, ri.id or 0))
    if not ordered_items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This saved routine has no products to log.",
        )

    target_date = (
        request.log_date
        if (request and request.log_date is not None)
        else datetime.now(timezone.utc).date()
    )
    default_slot = routine.routine_type.upper().strip() if routine.routine_type in ("AM", "PM") else "AM"
    slot = (request.time_of_day.upper().strip() if (request and request.time_of_day) else default_slot)
    if slot not in {"AM", "PM"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="timeOfDay must be 'AM' or 'PM'.",
        )

    notes = (request.notes.strip()[:255] if (request and request.notes and request.notes.strip()) else f"Logged from saved routine: {routine.name}"[:255])

    existing_logs = (
        db.query(UsageLog)
        .filter(
            UsageLog.user_id == current_user.id,
            UsageLog.routine_id == routine.id,
            UsageLog.log_date == target_date,
            UsageLog.time_of_day == slot,
        )
        .all()
    )
    already_logged_product_ids = {l.product_id for l in existing_logs}

    new_entries: List[UsageLog] = []
    seen_in_routine = set()
    skipped_count = 0
    for ri in ordered_items:
        if ri.product_id in seen_in_routine:
            continue
        seen_in_routine.add(ri.product_id)
        if ri.product_id in already_logged_product_ids:
            skipped_count += 1
            continue
        entry = UsageLog(
            user_id=current_user.id,
            product_id=ri.product_id,
            routine_id=routine.id,
            log_date=target_date,
            time_of_day=slot,
            notes=notes,
        )
        db.add(entry)
        new_entries.append(entry)

    if new_entries:
        db.commit()
        for entry in new_entries:
            db.refresh(entry)

    log_dtos = [
        UsageLogDto(
            id=l.id,
            productId=l.product_id,
            productName=l.product.name if l.product else f"Product #{l.product_id}",
            routineId=l.routine_id,
            logDate=l.log_date.isoformat(),
            timeOfDay=l.time_of_day,
            notes=l.notes,
            createdAt=utc_iso(l.created_at),
        )
        for l in new_entries
    ]

    already_all = len(new_entries) == 0 and skipped_count > 0
    if already_all:
        msg = f"Routine '{routine.name}' was already logged for {target_date.isoformat()} ({slot}). No duplicates created."
    elif skipped_count > 0:
        msg = f"Logged {len(new_entries)} new product(s) from '{routine.name}' for {target_date.isoformat()} ({slot}); skipped {skipped_count} already logged."
    else:
        msg = f"Logged {len(new_entries)} product(s) from '{routine.name}' for {target_date.isoformat()} ({slot})."

    return ApiResponse(
        success=True,
        message=msg,
        data=LogRoutineUsedResponseDto(
            routineId=routine.id,
            routineName=routine.name,
            logDate=target_date.isoformat(),
            timeOfDay=slot,
            loggedCount=len(new_entries),
            skippedCount=skipped_count,
            alreadyLogged=already_all,
            logs=log_dtos,
        ),
    )
