import math
import os
from datetime import datetime, timezone
import cv2
import numpy as np

MODEL_VERSION = "v1.0.0-classical-cv"

# Aligned with existing 0–100 scale of adaptive_engine reliability thresholds (0.50 / 0.75)
QUALITY_HIGH_THRESHOLD = 75.0
QUALITY_MEDIUM_THRESHOLD = 50.0


def get_image_quality_label(score: float) -> str:
    """Map a 0–100 image quality score to LOW, MEDIUM, or HIGH using existing thresholds."""
    try:
        numeric = float(score)
    except (TypeError, ValueError):
        return "LOW"
    if not math.isfinite(numeric):
        return "LOW"
    if numeric >= QUALITY_HIGH_THRESHOLD:
        return "HIGH"
    if numeric >= QUALITY_MEDIUM_THRESHOLD:
        return "MEDIUM"
    return "LOW"

def _load_face_cascade() -> cv2.CascadeClassifier:
    """Load OpenCV's frontal face Haar Cascade safely even from Unicode paths on Windows."""
    cascade_path = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
    classifier = cv2.CascadeClassifier()
    if os.path.exists(cascade_path):
        with open(cascade_path, "r", encoding="utf-8") as fh:
            xml_content = fh.read()
        fs = cv2.FileStorage(xml_content, cv2.FILE_STORAGE_READ | cv2.FILE_STORAGE_MEMORY)
        try:
            classifier.read(fs.getFirstTopLevelNode())
        finally:
            fs.release()
    if classifier.empty():
        classifier = cv2.CascadeClassifier(cascade_path)
    return classifier


# Load pre-trained Haar Cascade face detector from OpenCV
face_cascade = _load_face_cascade()


def check_image_quality(image_bytes: bytes) -> dict:
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        return {
            "is_valid": False,
            "blur_score": 0.0,
            "brightness_score": 0.0,
            "face_detected": False,
            "message": "Image file could not be decoded. Please upload a valid JPG or PNG image.",
            "decoded_image": None,
            "faces": ()
        }

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    blur_score = round(float(laplacian_var), 2)
    brightness_score = round(float(np.mean(gray)), 2)

    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(60, 60)
    )
    face_detected = len(faces) > 0

    is_valid = True
    error_reasons = []

    if blur_score < 40.0:
        is_valid = False
        error_reasons.append("Image is too blurry. Please hold the camera steady.")

    if brightness_score < 35.0:
        is_valid = False
        error_reasons.append("Image is too dark. Please take photo in better lighting.")
    elif brightness_score > 225.0:
        is_valid = False
        error_reasons.append("Image is overexposed/too bright.")

    if not face_detected:
        is_valid = False
        error_reasons.append("No clear face detected. Please ensure your face is clearly visible and facing the camera.")

    if is_valid:
        message = "Image quality is good for facial skin analysis."
    else:
        message = " ".join(error_reasons)

    return {
        "is_valid": is_valid,
        "blur_score": blur_score,
        "brightness_score": brightness_score,
        "face_detected": face_detected,
        "message": message,
        "decoded_image": img,
        "faces": faces
    }


def analyze_skin_features(image_bytes: bytes) -> dict:
    quality = check_image_quality(image_bytes)

    if not quality["is_valid"]:
        return {
            "success": False,
            "image_quality_score": quality["brightness_score"],
            "image_quality_label": "LOW",
            "skin_type": "unknown",
            "features": [],
            "detected_concerns": [],
            "model_version": MODEL_VERSION,
            "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
            "message": quality["message"]
        }

    img = quality["decoded_image"]
    faces = quality["faces"]

    x, y, w, h = faces[0]
    face_roi = img[y:y+h, x:x+w]

    hsv_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2HSV)
    lab_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2LAB)
    gray_face = cv2.cvtColor(face_roi, cv2.COLOR_BGR2GRAY)

    # 1. Oiliness
    v_channel = hsv_face[:, :, 2]
    shiny_pixels = np.count_nonzero(v_channel > 210)
    total_pixels = v_channel.size
    oiliness_ratio = shiny_pixels / total_pixels
    oiliness_score = min(round(float(oiliness_ratio * 4.0), 2), 1.0)

    # 2. Redness
    a_channel = lab_face[:, :, 1]
    mean_redness = float(np.mean(a_channel))
    redness_normalized = max(0.0, min(1.0, (mean_redness - 135.0) / 25.0))
    redness_score = round(float(redness_normalized), 2)

    # 3. Texture
    edges = cv2.Canny(gray_face, 50, 150)
    edge_ratio = np.count_nonzero(edges) / total_pixels
    texture_score = min(round(float(edge_ratio * 10.0), 2), 1.0)

    # 4. Hydration
    std_dev_lum = float(np.std(gray_face))
    hydration_est = max(0.1, min(0.95, 1.0 - (std_dev_lum / 100.0)))
    hydration_score = round(float(hydration_est), 2)

    if oiliness_score >= 0.55:
        skin_type = "oily"
    elif oiliness_score <= 0.25 and hydration_score < 0.50:
        skin_type = "dry"
    elif oiliness_score > 0.35 and hydration_score < 0.60:
        skin_type = "combination"
    else:
        skin_type = "normal"

    concerns = []
    if oiliness_score >= 0.50:
        concerns.append("excess_oil")
    if redness_score >= 0.45:
        concerns.append("redness_sensitivity")
    if texture_score >= 0.40:
        concerns.append("enlarged_pores")
    if hydration_score <= 0.40:
        concerns.append("dehydration")

    features = [
        {"feature_name": "oiliness", "value": oiliness_score, "confidence": 0.85},
        {"feature_name": "hydration", "value": hydration_score, "confidence": 0.80},
        {"feature_name": "redness", "value": redness_score, "confidence": 0.88},
        {"feature_name": "texture", "value": texture_score, "confidence": 0.82}
    ]

    overall_quality = min(100.0, round(float(quality["blur_score"] / 2.0), 1))

    return {
        "success": True,
        "image_quality_score": overall_quality,
        "image_quality_label": get_image_quality_label(overall_quality),
        "skin_type": skin_type,
        "features": features,
        "detected_concerns": concerns,
        "model_version": MODEL_VERSION,
        "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
        "message": "Skin analysis completed successfully."
    }
