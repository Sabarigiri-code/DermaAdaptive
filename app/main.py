import os
from fastapi import FastAPI, Depends, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.db import get_db, ensure_auth_schema, engine
from app.models import User
from app.schemas import (
    RegisterRequest,
    LoginRequest,
    AuthResponse,
    UserResponse,
    HealthResponse
)
from app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    set_session_cookie
)
from app.api import router as api_router
from app.auth_routes import router as auth_router

app = FastAPI(
    title="Context-Aware Skincare Recommendation API",
    description="Python FastAPI backend core for skincare recommendation system",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_static_cache(request: Request, call_next):
    """Ensure updated HTML/CSS/JS files are revalidated immediately by browsers."""
    response = await call_next(request)
    path = request.url.path.lower()
    if path == "/" or path.endswith((".html", ".js", ".css")):
        response.headers["Cache-Control"] = "no-cache"
    return response

# Include authentication, business, recommendation, AI, and longitudinal tracking endpoints
app.include_router(auth_router)
app.include_router(api_router)


@app.on_event("startup")
def startup_event():
    """Ensure database schema and essential seeds are initialized on launch."""
    try:
        ensure_auth_schema(engine)
        from app.seed import seed_database
        seed_database()
    except Exception as e:
        print(f"Startup notice: {e}")


@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check():
    """Health check endpoint to verify backend service status."""
    return {
        "status": "UP",
        "service": "skincare-python-core",
        "version": "1.0.0"
    }


@app.post("/api/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED, tags=["Auth"])
def register(request: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    """Register a new user account."""
    clean_email = request.email.lower().strip()

    # 1. Check duplicate email
    existing_user = db.query(User).filter(User.email == clean_email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered. Please login."
        )

    # 2. Hash password and save new User
    hashed_pwd = hash_password(request.password)
    new_user = User(
        email=clean_email,
        password_hash=hashed_pwd,
        full_name=request.full_name.strip(),
        role="ROLE_USER",
        is_active=True
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    # 3. Generate JWT token
    token = create_access_token(new_user.email)
    set_session_cookie(response, token)

    return {
        "token": token,
        "access_token": token,
        "token_type": "Bearer",
        "user": UserResponse.model_validate(new_user)
    }


@app.post("/api/auth/login", response_model=AuthResponse, tags=["Auth"])
def login(request: LoginRequest, response: Response, db: Session = Depends(get_db)):
    """Authenticate user with email and password."""
    clean_email = request.email.lower().strip()

    user = db.query(User).filter(User.email == clean_email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    if not verify_password(request.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated"
        )

    token = create_access_token(user.email)
    set_session_cookie(response, token)

    return {
        "token": token,
        "access_token": token,
        "token_type": "Bearer",
        "user": UserResponse.model_validate(user)
    }


@app.get("/api/auth/me", response_model=UserResponse, tags=["Auth"])
def get_me(current_user: User = Depends(get_current_user)):
    """Retrieve current authenticated user profile."""
    return UserResponse.model_validate(current_user)


# Static frontend serving
STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")
if os.path.exists(STATIC_DIR):
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
