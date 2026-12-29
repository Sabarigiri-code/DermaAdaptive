from datetime import datetime, timezone
from sqlalchemy import (
    Column, BigInteger, Integer, String, Text, Boolean, Numeric, DateTime, Date, ForeignKey
)
from sqlalchemy.orm import relationship
from app.db import Base


def _utcnow():
    return datetime.now(timezone.utc)


def as_utc(dt):
    """Ensure SQLite naive datetimes are treated as UTC-aware datetimes."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def utc_iso(dt):
    """Serialize a datetime as a timezone-aware UTC ISO-8601 string."""
    utc_dt = as_utc(dt)
    return utc_dt.isoformat() if utc_dt is not None else ""


class User(Base):
    __tablename__ = "users"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    email = Column(String(150), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(100), nullable=False)
    first_name = Column(String(60), nullable=True)
    last_name = Column(String(60), nullable=True)
    country_code = Column(String(10), nullable=True)
    mobile_number = Column(String(30), nullable=True)
    email_verified = Column(Boolean, nullable=False, default=False)
    email_updates_opt_in = Column(Boolean, nullable=False, default=False)
    terms_accepted = Column(Boolean, nullable=False, default=False)
    terms_accepted_at = Column(DateTime, nullable=True)
    auth_provider = Column(String(30), nullable=False, default="local")
    google_sub = Column(String(128), unique=True, nullable=True, index=True)
    avatar_url = Column(String(500), nullable=True)
    role = Column(String(30), nullable=False, default="ROLE_USER")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    # Relationships
    profile = relationship("UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    skin_profile = relationship("SkinProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    restrictions = relationship("IngredientRestriction", back_populates="user", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="user", cascade="all, delete-orphan")
    analyses = relationship("SkinAnalysis", back_populates="user", cascade="all, delete-orphan")
    environment_contexts = relationship("EnvironmentContext", back_populates="user", cascade="all, delete-orphan")
    usage_logs = relationship("UsageLog", back_populates="user", cascade="all, delete-orphan")
    feedbacks = relationship("Feedback", back_populates="user", cascade="all, delete-orphan")
    progress_records = relationship("ProgressRecord", back_populates="user", cascade="all, delete-orphan")
    routines = relationship("Routine", back_populates="user", cascade="all, delete-orphan")


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    age = Column(Integer, nullable=True)
    gender = Column(String(20), nullable=True)
    budget_level = Column(String(20), default="MEDIUM")
    location_city = Column(String(100), nullable=True)
    location_lat = Column(Numeric(10, 7), nullable=True)
    location_lng = Column(Numeric(10, 7), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="profile")


class SkinProfile(Base):
    __tablename__ = "skin_profiles"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    self_reported_skin_type = Column(String(30), nullable=False, default="normal")
    sensitivity_level = Column(String(20), default="MODERATE")
    primary_concerns = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="skin_profile")


class ProductCategory(Base):
    __tablename__ = "product_categories"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    name = Column(String(50), unique=True, nullable=False)
    step_order = Column(Integer, nullable=False, default=1)
    description = Column(String(255), nullable=True)

    products = relationship("Product", back_populates="category")


class Ingredient(Base):
    __tablename__ = "ingredients"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    inci_name = Column(String(200), unique=True, nullable=False, index=True)
    common_name = Column(String(150), nullable=True)
    function_description = Column(Text, nullable=True)
    comedogenic_rating = Column(Integer, default=0)
    irritancy_rating = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_utcnow)


class IngredientRestriction(Base):
    __tablename__ = "ingredient_restrictions"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    ingredient_id = Column(BigInteger, ForeignKey("ingredients.id", ondelete="CASCADE"), nullable=False)
    reason = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="restrictions")
    ingredient = relationship("Ingredient")


class Product(Base):
    __tablename__ = "products"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    brand = Column(String(100), nullable=False)
    category_id = Column(BigInteger, ForeignKey("product_categories.id"), nullable=False)
    skin_type_suitability = Column(String(100), nullable=False, default="all")
    price = Column(Numeric(10, 2), nullable=False, default=0.00)
    description = Column(Text, nullable=True)
    usage_instructions = Column(Text, nullable=True)
    image_url = Column(String(255), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    category = relationship("ProductCategory", back_populates="products")
    product_ingredients = relationship("ProductIngredient", back_populates="product", cascade="all, delete-orphan")


class ProductIngredient(Base):
    __tablename__ = "product_ingredients"

    product_id = Column(BigInteger().with_variant(Integer, "sqlite"), ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    ingredient_id = Column(BigInteger().with_variant(Integer, "sqlite"), ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True)
    is_key_ingredient = Column(Boolean, default=False)

    product = relationship("Product", back_populates="product_ingredients")
    ingredient = relationship("Ingredient")


class Routine(Base):
    __tablename__ = "routines"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(100), nullable=False)
    routine_type = Column(String(20), nullable=False)  # AM, PM, CUSTOM
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    user = relationship("User", back_populates="routines")
    items = relationship("RoutineItem", back_populates="routine", cascade="all, delete-orphan")


class RoutineItem(Base):
    __tablename__ = "routine_items"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    routine_id = Column(BigInteger, ForeignKey("routines.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(BigInteger, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    order_index = Column(Integer, nullable=False, default=1)
    instructions = Column(String(255), nullable=True)

    routine = relationship("Routine", back_populates="items")
    product = relationship("Product")


class SkinAnalysis(Base):
    __tablename__ = "skin_analyses"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    image_file_path = Column(String(255), nullable=False, default="uploads/in-memory")
    quality_score = Column(Numeric(5, 2), nullable=False, default=0.0)
    detected_skin_type = Column(String(30), nullable=False, default="unknown")
    model_version = Column(String(50), nullable=False, default="v1.0.0-classical-cv")
    is_follow_up = Column(Boolean, nullable=False, default=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="analyses")
    features = relationship("SkinFeature", back_populates="analysis", cascade="all, delete-orphan")


class SkinFeature(Base):
    __tablename__ = "skin_features"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    skin_analysis_id = Column(BigInteger, ForeignKey("skin_analyses.id", ondelete="CASCADE"), nullable=False)
    feature_name = Column(String(50), nullable=False)
    feature_value = Column(Numeric(5, 4), nullable=False)
    confidence = Column(Numeric(5, 4), nullable=False)

    analysis = relationship("SkinAnalysis", back_populates="features")


class EnvironmentContext(Base):
    __tablename__ = "environment_contexts"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    temperature = Column(Numeric(5, 2), nullable=True)
    humidity = Column(Numeric(5, 2), nullable=True)
    uv_index = Column(Numeric(4, 2), nullable=True)
    air_quality_index = Column(Integer, nullable=True)
    weather_condition = Column(String(100), nullable=True)
    recorded_at = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="environment_contexts")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    skin_analysis_id = Column(BigInteger, ForeignKey("skin_analyses.id", ondelete="SET NULL"), nullable=True)
    environment_context_id = Column(BigInteger, ForeignKey("environment_contexts.id", ondelete="SET NULL"), nullable=True)
    routine_type = Column(String(20), nullable=False, default="AM")
    status = Column(String(30), nullable=False, default="ACTIVE")
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="recommendations")
    items = relationship("RecommendationItem", back_populates="recommendation", cascade="all, delete-orphan")
    analysis = relationship("SkinAnalysis")
    environment = relationship("EnvironmentContext")


class RecommendationItem(Base):
    __tablename__ = "recommendation_items"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    recommendation_id = Column(BigInteger, ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(BigInteger, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    rank_order = Column(Integer, nullable=False, default=1)
    match_score = Column(Numeric(5, 2), nullable=False)
    safety_status = Column(String(30), nullable=False, default="SAFE")
    match_reason = Column(Text, nullable=False)
    supporting_factors = Column(Text, nullable=True)

    recommendation = relationship("Recommendation", back_populates="items")
    product = relationship("Product")


class UsageLog(Base):
    __tablename__ = "usage_logs"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(BigInteger, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    routine_id = Column(BigInteger, ForeignKey("routines.id", ondelete="SET NULL"), nullable=True)
    log_date = Column(Date, nullable=False)
    time_of_day = Column(String(10), nullable=False)  # AM, PM
    notes = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="usage_logs")
    product = relationship("Product")
    routine = relationship("Routine")


class Feedback(Base):
    __tablename__ = "feedbacks"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    product_id = Column(BigInteger, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    rating = Column(Integer, nullable=False)  # 1 to 5
    effect_observed = Column(String(100), nullable=True)  # improved, no_change, irritation, breakout
    caused_breakout = Column(Boolean, default=False)
    comments = Column(Text, nullable=True)
    feedback_date = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="feedbacks")
    product = relationship("Product")


class ProgressRecord(Base):
    __tablename__ = "progress_records"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    previous_analysis_id = Column(BigInteger, ForeignKey("skin_analyses.id", ondelete="CASCADE"), nullable=False)
    current_analysis_id = Column(BigInteger, ForeignKey("skin_analyses.id", ondelete="CASCADE"), nullable=False)
    feature_deltas_json = Column(Text, nullable=False)
    days_elapsed = Column(Integer, nullable=False, default=0)
    overall_progress_status = Column(String(50), nullable=True)  # improved, maintained, needs_adjustment
    evaluation_notes = Column(Text, nullable=True)
    recorded_at = Column(DateTime, default=_utcnow)

    user = relationship("User", back_populates="progress_records")
    previous_analysis = relationship("SkinAnalysis", foreign_keys=[previous_analysis_id])
    current_analysis = relationship("SkinAnalysis", foreign_keys=[current_analysis_id])


class EmailOTP(Base):
    """Stores hashed one-time passcodes for email verification and passwordless login."""
    __tablename__ = "email_otps"

    id = Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    email = Column(String(150), nullable=False, index=True)
    purpose = Column(String(30), nullable=False, index=True)  # register | email_auth
    otp_hash = Column(String(160), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    resend_available_at = Column(DateTime, nullable=False)
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=5)
    is_used = Column(Boolean, nullable=False, default=False)
    verified_at = Column(DateTime, nullable=True)
    verification_token_hash = Column(String(160), nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=_utcnow)
