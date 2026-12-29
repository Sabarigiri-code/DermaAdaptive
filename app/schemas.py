from datetime import datetime, date, timezone
from decimal import Decimal
from typing import Any, Dict, Generic, List, Optional, TypeVar
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    model_config = ConfigDict(populate_by_name=True)

    success: bool = True
    message: str = "Success"
    data: Optional[T] = None
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# -------------------------------------------------------------
# Auth Schemas
# -------------------------------------------------------------
class RegisterRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    full_name: str = Field(..., min_length=2, max_length=100, alias="fullName")
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=6, max_length=50)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    email: str
    full_name: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    country_code: Optional[str] = None
    mobile_number: Optional[str] = None
    email_verified: bool = False
    email_updates_opt_in: bool = False
    terms_accepted: bool = False
    auth_provider: str = "local"
    avatar_url: Optional[str] = None
    role: str
    is_active: bool = True


class AuthResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    token: str
    access_token: Optional[str] = None
    token_type: str = "Bearer"
    user: UserResponse


class CountryCodeDto(BaseModel):
    iso: str
    name: str
    dial_code: str
    example: str


class AuthConfigResponse(BaseModel):
    google_enabled: bool
    google_client_id: Optional[str] = None
    email_otp_enabled: bool
    otp_expire_seconds: int
    resend_cooldown_seconds: int
    countries: List[CountryCodeDto]


class SendOtpRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    purpose: str = Field("register", pattern="^(register|email_auth)$")
    first_name: Optional[str] = Field(None, max_length=60)


class SendOtpResponse(BaseModel):
    success: bool = True
    message: str
    email: str
    expires_in_seconds: int
    resend_cooldown_seconds: int
    account_exists: bool = False


class VerifyOtpRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=150)
    otp: str = Field(..., min_length=4, max_length=10)
    purpose: str = Field("email_auth", pattern="^(register|email_auth)$")


class VerifyOtpResponse(BaseModel):
    success: bool = True
    message: str
    verified: bool
    account_exists: bool
    email: str
    verification_token: Optional[str] = None
    auth: Optional[AuthResponse] = None


class OtpRegisterRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    first_name: str = Field(..., min_length=1, max_length=60, alias="firstName")
    last_name: str = Field(..., min_length=1, max_length=60, alias="lastName")
    email: str = Field(..., min_length=3, max_length=150)
    country_iso: str = Field("IN", min_length=2, max_length=4, alias="countryIso")
    mobile_number: str = Field(..., min_length=4, max_length=30, alias="mobileNumber")
    otp: Optional[str] = Field(None, min_length=4, max_length=10)
    verification_token: Optional[str] = Field(None, alias="verificationToken")
    email_updates_opt_in: bool = Field(False, alias="emailUpdatesOptIn")
    terms_accepted: bool = Field(..., alias="termsAccepted")


class DeleteAccountRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    confirmation_text: str = Field(..., min_length=1, max_length=20, alias="confirmationText")
    confirm_email: str = Field(..., min_length=3, max_length=150, alias="confirmEmail")
    current_password: Optional[str] = Field(None, max_length=255, alias="currentPassword")


class DeleteAccountResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    success: bool = True
    message: str
    deleted_photos_count: int = Field(0, alias="deletedPhotosCount")
    skipped_photos_count: int = Field(0, alias="skippedPhotosCount")


class GoogleAuthRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id_token: str = Field(..., min_length=10, alias="idToken")


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


# -------------------------------------------------------------
# User Profile Schemas
# -------------------------------------------------------------
class UserProfileDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: Optional[int] = None
    age: Optional[int] = Field(None, ge=10, le=120)
    gender: Optional[str] = "PREFER_NOT_TO_SAY"
    budget_level: Optional[str] = Field("MEDIUM", alias="budgetLevel")
    location_city: Optional[str] = Field(None, alias="locationCity")
    location_lat: Optional[Decimal] = Field(None, alias="locationLat")
    location_lng: Optional[Decimal] = Field(None, alias="locationLng")


# -------------------------------------------------------------
# Skin Profile Schemas
# -------------------------------------------------------------
class SkinProfileDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: Optional[int] = None
    self_reported_skin_type: str = Field("normal", alias="selfReportedSkinType")
    sensitivity_level: Optional[str] = Field("MODERATE", alias="sensitivityLevel")
    primary_concerns: Optional[str] = Field("", alias="primaryConcerns")


# -------------------------------------------------------------
# Ingredient & Restriction Schemas
# -------------------------------------------------------------
class IngredientDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    inci_name: str = Field(..., alias="inciName")
    common_name: Optional[str] = Field(None, alias="commonName")
    function_description: Optional[str] = Field(None, alias="functionDescription")
    comedogenic_rating: Optional[int] = Field(0, alias="comedogenicRating")
    irritancy_rating: Optional[int] = Field(0, alias="irritancyRating")


class AddRestrictionRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ingredient_id: int = Field(..., alias="ingredientId")
    reason: Optional[str] = None


class IngredientRestrictionDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    ingredient_id: int = Field(..., alias="ingredientId")
    ingredient_inci_name: str = Field(..., alias="ingredientInciName")
    ingredient_common_name: Optional[str] = Field(None, alias="ingredientCommonName")
    comedogenic_rating: Optional[int] = Field(0, alias="comedogenicRating")
    irritancy_rating: Optional[int] = Field(0, alias="irritancyRating")
    reason: Optional[str] = None


# -------------------------------------------------------------
# Product & Category Schemas
# -------------------------------------------------------------
class CategoryDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    name: str
    step_order: int = Field(1, alias="stepOrder")
    description: Optional[str] = None


class ProductDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    name: str
    brand: str
    category_id: Optional[int] = Field(None, alias="categoryId")
    category_name: Optional[str] = Field(None, alias="categoryName")
    step_order: Optional[int] = Field(1, alias="stepOrder")
    skin_type_suitability: str = Field("all", alias="skinTypeSuitability")
    price: Decimal = Decimal("0.00")
    description: Optional[str] = None
    usage_instructions: Optional[str] = Field(None, alias="usageInstructions")
    image_url: Optional[str] = Field(None, alias="imageUrl")


class ProductIngredientDetailDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ingredient_id: int = Field(..., alias="ingredientId")
    inci_name: str = Field(..., alias="inciName")
    common_name: Optional[str] = Field(None, alias="commonName")
    function_description: Optional[str] = Field(None, alias="functionDescription")
    comedogenic_rating: Optional[int] = Field(0, alias="comedogenicRating")
    irritancy_rating: Optional[int] = Field(0, alias="irritancyRating")
    key_ingredient: bool = Field(False, alias="keyIngredient")


class ProductDetailDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    product: ProductDto
    ingredients: List[ProductIngredientDetailDto] = []


# -------------------------------------------------------------
# Recommendation Schemas
# -------------------------------------------------------------
class RecommendationItemDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: Optional[int] = None
    product: ProductDto
    rank_order: int = Field(..., alias="rankOrder")
    match_score: Decimal = Field(..., alias="matchScore")
    base_score: Optional[Decimal] = Field(None, alias="baseScore")
    delta_score: Optional[Decimal] = Field(None, alias="deltaScore")
    safety_status: str = Field("SAFE", alias="safetyStatus")
    match_reason: str = Field(..., alias="matchReason")
    supporting_factors: Optional[str] = Field(None, alias="supportingFactors")


class RoutineRecommendationDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    routine_name: str = Field(..., alias="routineName")
    description: str
    steps: List[RecommendationItemDto] = []


class RecommendationResponseDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    status: str
    created_at: Optional[datetime] = Field(None, alias="createdAt")
    user_skin_type: Optional[str] = Field(None, alias="userSkinType")
    user_primary_concerns: List[str] = Field([], alias="userPrimaryConcerns")
    filtered_out_allergenic_ingredients: List[str] = Field([], alias="filteredOutAllergenicIngredients")
    all_ranked_products: List[RecommendationItemDto] = Field([], alias="allRankedProducts")
    am_routine: Optional[RoutineRecommendationDto] = Field(None, alias="amRoutine")
    pm_routine: Optional[RoutineRecommendationDto] = Field(None, alias="pmRoutine")


# -------------------------------------------------------------
# AI Facial Analysis Schemas
# -------------------------------------------------------------
class QualityCheckResult(BaseModel):
    is_valid: bool
    blur_score: float
    brightness_score: float
    face_detected: bool
    message: str


class SkinFeatureItem(BaseModel):
    feature_name: str
    value: float
    confidence: float


class FaceAnalysisResult(BaseModel):
    success: bool
    image_quality_score: float
    image_quality_label: Optional[str] = None
    skin_type: str
    features: List[SkinFeatureItem]
    detected_concerns: List[str]
    model_version: str
    analysis_timestamp: str
    message: str


# -------------------------------------------------------------
# Phase 4: Longitudinal, Environment, Usage & Feedback Schemas
# -------------------------------------------------------------
class SkinAnalysisHistoryItemDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    quality_score: float = Field(..., alias="qualityScore")
    detected_skin_type: str = Field(..., alias="detectedSkinType")
    model_version: str = Field(..., alias="modelVersion")
    concerns: List[str] = []
    created_at: str = Field(..., alias="createdAt")
    features: List[SkinFeatureItem] = []
    has_photo: bool = Field(False, alias="hasPhoto")
    photo_status: str = Field("in_memory", alias="photoStatus")


class DeleteAnalysisPhotoResponseDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    analysis_id: int = Field(..., alias="analysisId")
    status: str  # deleted, missing, in_memory_only, already_cleared
    file_deleted: bool = Field(..., alias="fileDeleted")
    path_cleared: bool = Field(..., alias="pathCleared")
    metrics_preserved: bool = Field(True, alias="metricsPreserved")
    progress_preserved: bool = Field(True, alias="progressPreserved")
    recommendations_preserved: bool = Field(True, alias="recommendationsPreserved")


class FeatureDeltaDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    feature_name: str = Field(..., alias="featureName")
    baseline_value: float = Field(..., alias="baselineValue")
    current_value: float = Field(..., alias="currentValue")
    delta: float
    direction: str  # increased, decreased, stable


class ProgressSummaryDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    has_data: bool = Field(..., alias="hasData")
    analysis_count: int = Field(..., alias="analysisCount")
    baseline_analysis_id: Optional[int] = Field(None, alias="baselineAnalysisId")
    baseline_date: Optional[str] = Field(None, alias="baselineDate")
    latest_analysis_id: Optional[int] = Field(None, alias="latestAnalysisId")
    latest_date: Optional[str] = Field(None, alias="latestDate")
    days_elapsed: int = Field(0, alias="daysElapsed")
    deltas: List[FeatureDeltaDto] = []
    overall_status: str = Field("baseline_established", alias="overallStatus")
    message: str
    history_points: List[dict] = Field([], alias="historyPoints")


class EnvironmentLocationRequest(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class EnvironmentContextDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    location: str
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    uv_index: Optional[float] = Field(None, alias="uvIndex")
    air_quality_index: Optional[int] = Field(None, alias="airQualityIndex")
    weather_condition: Optional[str] = Field(None, alias="weatherCondition")
    recorded_at: Optional[str] = Field(None, alias="recordedAt")
    is_live: bool = Field(True, alias="isLive")
    source: str = "Open-Meteo"
    timezone: Optional[str] = None


class UsageLogRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    product_id: int = Field(..., alias="productId")
    routine_id: Optional[int] = Field(None, alias="routineId")
    log_date: Optional[date] = Field(default_factory=lambda: datetime.now(timezone.utc).date(), alias="logDate")
    time_of_day: str = Field("AM", alias="timeOfDay")  # AM, PM
    notes: Optional[str] = None


class UsageLogDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    product_id: int = Field(..., alias="productId")
    product_name: str = Field(..., alias="productName")
    routine_id: Optional[int] = Field(None, alias="routineId")
    log_date: str = Field(..., alias="logDate")
    time_of_day: str = Field(..., alias="timeOfDay")
    notes: Optional[str] = None
    created_at: str = Field(..., alias="createdAt")


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    product_id: int = Field(..., alias="productId")
    rating: int = Field(..., ge=1, le=5)
    effect_observed: Optional[str] = Field("no_change", alias="effectObserved")  # improved, no_change, irritation, breakout
    caused_breakout: bool = Field(False, alias="causedBreakout")
    comments: Optional[str] = None


class FeedbackDto(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    product_id: int = Field(..., alias="productId")
    product_name: str = Field(..., alias="productName")
    rating: int
    effect_observed: Optional[str] = Field(None, alias="effectObserved")
    caused_breakout: bool = Field(False, alias="causedBreakout")
    comments: Optional[str] = None
    feedback_date: str = Field(..., alias="feedbackDate")


class RecommendationHistoryItemDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    routine_type: str = Field(..., alias="routineType")
    status: str
    created_at: str = Field(..., alias="createdAt")
    items_count: int = Field(..., alias="itemsCount")
    items: List[RecommendationItemDto] = []


class AdaptiveEvidenceBreakdownDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    current_evidence: float = Field(..., alias="currentEvidence")
    history_evidence: float = Field(..., alias="historyEvidence")
    env_evidence: float = Field(..., alias="envEvidence")
    usage_evidence: float = Field(..., alias="usageEvidence")
    feedback_evidence: float = Field(..., alias="feedbackEvidence")
    is_contradictory: bool = Field(False, alias="isContradictory")
    contradiction_score: float = Field(0.0, alias="contradictionScore")
    consistency_factor: float = Field(1.0, alias="consistencyFactor")


class AdaptiveRecommendationResultDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    reliability_score: float = Field(..., alias="reliabilityScore")
    reliability_level: str = Field(..., alias="reliabilityLevel")  # HIGH, MEDIUM, LOW, INSUFFICIENT
    longitudinal_trend: str = Field(..., alias="longitudinalTrend")  # IMPROVING, STABLE, DECLINING, INSUFFICIENT_DATA
    adaptation_level: str = Field(..., alias="adaptationLevel")  # STRONG_ADAPTATION, MODERATE_ADAPTATION, CONSERVATIVE_ADAPTATION, RETAIN_PREVIOUS, INSUFFICIENT_EVIDENCE
    adaptation_factor: float = Field(..., alias="adaptationFactor")
    evidence_breakdown: AdaptiveEvidenceBreakdownDto = Field(..., alias="evidenceBreakdown")
    environmental_influence: Dict[str, Any] = Field(default_factory=dict, alias="environmentalInfluence")
    usage_influence: Dict[str, Any] = Field(default_factory=dict, alias="usageInfluence")
    feedback_influence: Dict[str, Any] = Field(default_factory=dict, alias="feedbackInfluence")
    previous_recommendation_id: Optional[int] = Field(None, alias="previousRecommendationId")
    retained_previous: bool = Field(False, alias="retainedPrevious")
    final_recommendation: RecommendationResponseDto = Field(..., alias="finalRecommendation")
    explanation: str
    timestamp: str


# -------------------------------------------------------------
# Saved Routines (reuses existing Routine & RoutineItem models)
# -------------------------------------------------------------
class SaveRoutineRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    routine_type: str = Field(..., alias="routineType")  # AM, PM
    name: Optional[str] = Field(None, max_length=100)
    recommendation_id: Optional[int] = Field(None, alias="recommendationId")
    product_ids: Optional[List[int]] = Field(None, alias="productIds")


class RoutineItemDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    product_id: int = Field(..., alias="productId")
    product_name: str = Field(..., alias="productName")
    brand: Optional[str] = None
    category_name: Optional[str] = Field(None, alias="categoryName")
    order_index: int = Field(..., alias="orderIndex")
    instructions: Optional[str] = None


class RoutineDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    name: str
    routine_type: str = Field(..., alias="routineType")
    is_active: bool = Field(True, alias="isActive")
    created_at: str = Field(..., alias="createdAt")
    updated_at: str = Field(..., alias="updatedAt")
    items: List[RoutineItemDto] = []


class LogRoutineUsedRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    log_date: Optional[date] = Field(
        default_factory=lambda: datetime.now(timezone.utc).date(),
        alias="logDate",
    )
    time_of_day: Optional[str] = Field(None, alias="timeOfDay")
    notes: Optional[str] = Field(None, max_length=255)


class LogRoutineUsedResponseDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    routine_id: int = Field(..., alias="routineId")
    routine_name: str = Field(..., alias="routineName")
    log_date: str = Field(..., alias="logDate")
    time_of_day: str = Field(..., alias="timeOfDay")
    logged_count: int = Field(..., alias="loggedCount")
    skipped_count: int = Field(..., alias="skippedCount")
    already_logged: bool = Field(False, alias="alreadyLogged")
    logs: List[UsageLogDto] = []


class ReplaceRoutineItemRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    old_product_id: int = Field(..., alias="oldProductId")
    new_product_id: int = Field(..., alias="newProductId")


# -------------------------------------------------------------
# Safe Product Alternative Finder
# -------------------------------------------------------------
class ProductAlternativeDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    product: ProductDto
    match_score: float = Field(..., alias="matchScore")
    slot_suitability_score: Optional[float] = Field(None, alias="slotSuitabilityScore")
    within_budget: bool = Field(True, alias="withinBudget")
    safety_status: str = Field("SAFE", alias="safetyStatus")
    reasons: List[str] = []


class ProductAlternativesResponseDto(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    target_product: ProductDto = Field(..., alias="targetProduct")
    target_status: str = Field(..., alias="targetStatus")
    target_exclusion_reasons: List[str] = Field(default_factory=list, alias="targetExclusionReasons")
    category_name: Optional[str] = Field(None, alias="categoryName")
    slot: Optional[str] = None
    user_skin_type: str = Field(..., alias="userSkinType")
    user_budget_level: str = Field(..., alias="userBudgetLevel")
    alternatives: List[ProductAlternativeDto] = []
    excluded_by_restriction_count: int = Field(0, alias="excludedByRestrictionCount")
    excluded_by_breakout_count: int = Field(0, alias="excludedByBreakoutCount")
    excluded_by_budget_count: int = Field(0, alias="excludedByBudgetCount")
    excluded_by_slot_count: int = Field(0, alias="excludedBySlotCount")
