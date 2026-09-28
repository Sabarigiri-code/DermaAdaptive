import cv2
import numpy as np

# Load pre-trained Haar Cascade face detector from OpenCV
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

def check_image_quality(image_bytes: bytes):
    """
    Checks image quality before facial analysis:
    1. Checks if image can be decoded.
    2. Calculates blur score using Laplacian variance.
    3. Calculates brightness using mean pixel intensity.
    4. Detects if at least one face is present in the image.
    """
    # Convert raw bytes to numpy array for OpenCV
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        return {
            "is_valid": False,
            "blur_score": 0.0,
            "brightness_score": 0.0,
            "face_detected": False,
            "message": "Image file could not be decoded. Please upload a valid JPG or PNG image."
        }

    # Convert to grayscale for calculations
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 1. Blur check using Laplacian variance
    # Low variance means edges are smooth (blurry image)
    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    blur_score = round(float(laplacian_var), 2)

    # 2. Brightness check using average grayscale value (0 to 255)
    brightness_score = round(float(np.mean(gray)), 2)

    # 3. Face detection check
    faces = face_cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(60, 60)
    )
    face_detected = len(faces) > 0

    # Quality decision logic
    is_valid = True
    error_reasons = []

    # Check blur threshold (typically > 50 is acceptable)
    if blur_score < 40.0:
        is_valid = False
        error_reasons.append("Image is too blurry. Please hold the camera steady.")

    # Check brightness range (under 40 is too dark, above 220 is washed out)
    if brightness_score < 35.0:
        is_valid = False
        error_reasons.append("Image is too dark. Please take photo in better lighting.")
    elif brightness_score > 225.0:
        is_valid = False
        error_reasons.append("Image is overexposed/too bright.")

    # Check face detection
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
