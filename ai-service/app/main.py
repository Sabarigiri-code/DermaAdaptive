from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.schemas import HealthResponse, QualityCheckResult, FaceAnalysisResult
from app.quality import check_image_quality
from app.analyzer import analyze_skin_features

app = FastAPI(
    title="Skincare AI Facial Analysis Service",
    description="Microservice for image quality checks, face detection, and skin feature extraction.",
    version="1.0.0"
)

# Enable CORS for communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health", response_model=HealthResponse)
def health_check():
    """Returns current health status of the AI service."""
    return {
        "status": "UP",
        "service": "skincare-ai-service",
        "version": "1.0.0"
    }

@app.post("/quality-check", response_model=QualityCheckResult)
async def quality_check_endpoint(file: UploadFile = File(...)):
    """Pre-checks image blur, lighting, and face detection before running full analysis."""
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image.")

    image_bytes = await file.read()
    result = check_image_quality(image_bytes)

    return {
        "is_valid": result["is_valid"],
        "blur_score": result["blur_score"],
        "brightness_score": result["brightness_score"],
        "face_detected": result["face_detected"],
        "message": result["message"]
    }

@app.post("/analyze-face", response_model=FaceAnalysisResult)
async def analyze_face_endpoint(file: UploadFile = File(...)):
    """Extracts standardized facial skin features and classifies skin characteristics."""
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image.")

    image_bytes = await file.read()
    result = analyze_skin_features(image_bytes)

    return result

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
