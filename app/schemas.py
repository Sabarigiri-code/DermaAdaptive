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
    role: str
    is_active: bool = True


class AuthResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    token: str
    access_token: Optional[str] = None
    token_type: str = "Bearer"
    user: UserResponse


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
