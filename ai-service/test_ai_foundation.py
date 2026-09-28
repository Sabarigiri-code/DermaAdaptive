import sys
import os
import cv2
import numpy as np

# Ensure app package is discoverable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.quality import check_image_quality
from app.analyzer import analyze_skin_features

def test_ai_pipeline():
    print(">>> Testing AI Foundation Microservice...")

    # 1. Test image quality check with invalid bytes
    invalid_res = check_image_quality(b"not an image")
    assert invalid_res["is_valid"] == False, "Failed to reject invalid bytes"
    print("  [PASS] Quality check correctly rejected invalid bytes.")

    # 2. Create a synthetic test image with a face-like structure
    synthetic_img = np.full((300, 300, 3), 160, dtype=np.uint8)
    # Draw simple oval/face region
    cv2.circle(synthetic_img, (150, 150), 90, (190, 180, 220), -1)
    # Eyes
    cv2.circle(synthetic_img, (120, 130), 10, (50, 50, 50), -1)
    cv2.circle(synthetic_img, (180, 130), 10, (50, 50, 50), -1)
    # Mouth
    cv2.ellipse(synthetic_img, (150, 200), (25, 10), 0, 0, 180, (60, 60, 180), -1)

    is_success, encoded_jpg = cv2.imencode('.jpg', synthetic_img)
    assert is_success, "Failed to encode test image"

    quality_res = check_image_quality(encoded_jpg.tobytes())
    print(f"  [PASS] Quality check evaluated synthetic image: blur={quality_res['blur_score']}, brightness={quality_res['brightness_score']}")

    # 3. Test skin feature analyzer
    analysis_res = analyze_skin_features(encoded_jpg.tobytes())
    print(f"  [PASS] Analysis completed with model version: {analysis_res['model_version']}")

    print(">>> AI Foundation Microservice verification successful!")

if __name__ == "__main__":
    test_ai_pipeline()
