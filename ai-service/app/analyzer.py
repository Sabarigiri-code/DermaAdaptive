import cv2
import numpy as np
from datetime import datetime
from app.quality import check_image_quality

MODEL_VERSION = "v1.0.0-classical-cv"

def analyze_skin_features(image_bytes: bytes):
    """
    Performs face detection and extracts measurable facial skin features.
    Returns structured skin metrics and detected concerns.
    """
    # First verify image quality
    quality = check_image_quality(image_bytes)

    if not quality["is_valid"]:
        return {
            "success": False,
            "image_quality_score": quality["brightness_score"],
            "skin_type": "unknown",
            "features": [],
            "detected_concerns": [],
            "model_version": MODEL_VERSION,
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "message": quality["message"]
        }

    img = quality["decoded_image"]
    faces = quality["faces"]

    # Select the largest detected face
    x, y, w, h = faces[0]
    face_roi = img[y:y+h, x:x+w]

    # Convert face region to HSV and LAB color spaces for skin feature analysis
    hsv_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2HSV)
    lab_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2LAB)
    gray_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)

    # 1. Oiliness / Shine Metric:
    # High value/brightness pixels in HSV space indicate specular reflection
    v_channel = hsv_face[:, :, 2]
    shiny_pixels = np.count_nonzero(v_channel > 210)
    total_pixels = v_channel.size
    oiliness_ratio = shiny_pixels / total_pixels
    # Normalize to 0.0 - 1.0 range
    oiliness_score = min(round(float(oiliness_ratio * 4.0), 2), 1.0)

    # 2. Redness / Erythema Metric:
    # Look at 'a' channel in LAB space (green to red axis; higher = more red)
    a_channel = lab_face[:, :, 1]
    mean_redness = np.mean(a_channel)
    # Baseline normal skin a* is around 135-145, redness pushes it above 150
    redness_normalized = max(0.0, min(1.0, (mean_redness - 135.0) / 25.0))
    redness_score = round(float(redness_normalized), 2)

    # 3. Texture / Pores Metric:
    # High frequency gradients detected using Canny edge detector
    edges = cv2.Canny(gray_face, 50, 150)
    edge_ratio = np.count_nonzero(edges) / total_pixels
    texture_score = min(round(float(edge_ratio * 10.0), 2), 1.0)

    # 4. Hydration Index:
    # Smoothness + even reflectance distribution
    std_dev_lum = np.std(gray_face)
    # Higher standard deviation in lighting usually means rougher/drier skin
    hydration_est = max(0.1, min(0.95, 1.0 - (std_dev_lum / 100.0)))
    hydration_score = round(float(hydration_est), 2)

    # 5. Determine Overall Skin Type from scores
    if oiliness_score >= 0.55:
        skin_type = "oily"
    elif oiliness_score <= 0.25 and hydration_score < 0.50:
        skin_type = "dry"
    elif oiliness_score > 0.35 and hydration_score < 0.60:
        skin_type = "combination"
    else:
        skin_type = "normal"

    # 6. Identify detected concerns
    concerns = []
    if oiliness_score >= 0.50:
        concerns.append("excess_oil")
    if redness_score >= 0.45:
        concerns.append("redness_sensitivity")
    if texture_score >= 0.40:
        concerns.append("enlarged_pores")
    if hydration_score <= 0.40:
        concerns.append("dehydration")

    # Build standardized feature list
    features = [
        {"feature_name": "oiliness", "value": oiliness_score, "confidence": 0.85},
        {"feature_name": "hydration", "value": hydration_score, "confidence": 0.80},
        {"feature_name": "redness", "value": redness_score, "confidence": 0.88},
        {"feature_name": "texture", "value": texture_score, "confidence": 0.82}
    ]

    # Overall image quality score (0 to 100 normalized)
    overall_quality = min(100.0, round(float(quality["blur_score"] / 2.0), 1))

    return {
        "success": True,
        "image_quality_score": overall_quality,
        "skin_type": skin_type,
        "features": features,
        "detected_concerns": concerns,
        "model_version": MODEL_VERSION,
        "analysis_timestamp": datetime.utcnow().isoformat(),
        "message": "Skin analysis completed successfully."
    }
