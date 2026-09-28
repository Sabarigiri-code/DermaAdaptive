from pydantic import BaseModel
from typing import Dict, List, Optional

class HealthResponse(BaseModel):
    status: str
    service: str
    version: str

class QualityCheckResult(BaseModel):
    is_valid: bool
    blur_score: float
    brightness_score: float
    face_detected: bool
    message: str

class SkinFeatureItem(BaseModel):
    feature_name: str
    value: float          # Normalized 0.0 to 1.0
    confidence: float     # 0.0 to 1.0

class FaceAnalysisResult(BaseModel):
    success: bool
    image_quality_score: float
    skin_type: str        # oily, dry, combination, normal
    features: List[SkinFeatureItem]
    detected_concerns: List[str]
    model_version: str
    analysis_timestamp: str
    message: str
