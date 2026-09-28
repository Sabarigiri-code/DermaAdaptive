# IMPLEMENTATION PLAN & ARCHITECTURE
## Context-Aware Adaptive Personalized Skincare Recommendation System

### 1. Architectural Overview
The system follows a modular 3-tier + AI microservice architecture:
1. **Frontend**: React (Vite) Single Page Application providing a responsive, professional UI for Users and Admins.
2. **Backend**: Spring Boot 3 (Java 17) REST API server handling authentication, domain business logic, relational data persistence, external context retrieval, and recommendation ranking orchestration.
3. **AI Service**: Python FastAPI service dedicated to computer vision tasks: image quality assessment, face detection, skin feature extraction, and standardized feature vector generation.
4. **Data Persistence**: MySQL 8.4 LTS relational database with Flyway version-controlled migrations.

```
+-----------------------------------------------------------+
|                   React + Vite Frontend                   |
+-----------------------------+-----------------------------+
                              | REST / JSON (JWT)
                              v
+-----------------------------------------------------------+
|              Spring Boot 3 Backend Service                |
|  - Security & JWT Auth                                    |
|  - Domain Business Logic (Users, Products, Routines)      |
|  - Recommendation Engine (Multi-stage scoring)            |
|  - Context Integration (Open-Meteo Weather/UV API)       |
|  - Local File Storage Service (Images)                    |
+--------------+-----------------------------+--------------+
               |                             |
     Internal  | REST                        | JPA / Hibernate
               v                             v
+-----------------------------+   +-------------------------+
|   Python FastAPI AI Engine  |   |    MySQL 8.4 Database   |
|  - Image Quality Check      |   |  - Users & Profiles     |
|  - Face Region Detection    |   |  - Products & Ingreds   |
|  - Skin Feature Extraction  |   |  - History & Feedback   |
+-----------------------------+   +-------------------------+
```

---

### 2. Proposed Directory Structure
```
FYP_SKIN_MAIN/
|-- backend/
|   |-- src/
|   |   |-- main/
|   |   |   |-- java/com/skincare/
|   |   |   |   |-- config/          # Security, WebMvc, Storage, Swagger configs
|   |   |   |   |-- controller/      # REST API Controllers
|   |   |   |   |-- dto/             # Request & Response DTOs
|   |   |   |   |-- model/           # JPA Entities
|   |   |   |   |-- repository/     # Spring Data Repositories
|   |   |   |   |-- service/         # Business Logic Services
|   |   |   |   |-- exception/       # Custom Exceptions & Global Handler
|   |   |   |   |-- util/            # Helper utilities
|   |   |   |   `-- SkincareApplication.java
|   |   |   `-- resources/
|   |   |       |-- db/migration/    # Flyway SQL migrations (V1, V2...)
|   |   |       `-- application.yml  # Spring Boot configuration
|   |   `-- test/                    # Backend unit & integration tests
|   |-- pom.xml
|   |-- Dockerfile
|   `-- mvnw.cmd
|-- ai-service/
|   |-- app/
|   |   |-- __init__.py
|   |   |-- main.py                  # FastAPI entry point & routes
|   |   |-- quality.py               # Image quality verification (blur, light, pose)
|   |   |-- analyzer.py              # Face detection & skin feature extraction
|   |   |-- schemas.py               # Pydantic input/output schemas
|   |   `-- config.py                # Environment configs
|   |-- tests/                       # AI service unit tests
|   |-- requirements.txt
|   `-- Dockerfile
|-- frontend/
|   |-- public/
|   |-- src/
|   |   |-- api/                     # Axios API clients & endpoints
|   |   |-- assets/                  # Icons & styling assets
|   |   |-- components/              # Common UI components (Navbar, Modal, Cards)
|   |   |-- context/                 # AuthContext & State management
|   |   |-- pages/                   # User & Admin screens
|   |   |-- App.jsx
|   |   |-- main.jsx
|   |   `-- index.css
|   |-- package.json
|   |-- vite.config.js
|   `-- Dockerfile
|-- docs/                            # Architecture, ERD, API specs
|-- uploads/                         # Local storage for facial images
|-- docker-compose.yml
|-- .env.example
|-- PROJECT_STATUS.md
`-- README.md
```

---

### 3. Database ER Model / Relational Schema
Key entities with relationships:
- `users`: id, email, password_hash, full_name, role (ROLE_USER, ROLE_ADMIN), created_at
- `user_profiles`: id, user_id (FK), age, gender, budget_level, location_city, location_lat, location_lng
- `skin_profiles`: id, user_id (FK), self_reported_skin_type, sensitivity_level, primary_concerns
- `allergies`: id, name, description
- `user_allergies`: user_id (FK), allergy_id (FK)
- `product_categories`: id, name, step_order (Cleanser, Toner, Serum, Moisturizer, Sunscreen)
- `ingredients`: id, incir_name, common_name, function, comedogenic_rating, irritancy_rating
- `ingredient_restrictions`: id, user_id (FK), ingredient_id (FK), reason
- `products`: id, name, brand, category_id (FK), skin_type_suitability, price, description, is_active
- `product_ingredients`: product_id (FK), ingredient_id (FK), is_key_ingredient
- `routines`: id, user_id (FK), name, routine_type (AM, PM), is_active
- `routine_items`: id, routine_id (FK), product_id (FK), order_index
- `environment_contexts`: id, user_id (FK), temperature, humidity, uv_index, air_quality_index, weather_condition, recorded_at
- `skin_analyses`: id, user_id (FK), image_url, quality_score, skin_type_detected, model_version, is_follow_up, created_at
- `skin_features`: id, skin_analysis_id (FK), feature_name (hydration, oiliness, redness, pores, spots), value, confidence
- `recommendations`: id, user_id (FK), skin_analysis_id (FK), environment_id (FK), status, created_at
- `recommendation_items`: id, recommendation_id (FK), product_id (FK), score, rank_order, match_reason, safety_status
- `usage_logs`: id, user_id (FK), product_id (FK), routine_id (FK), date_logged, notes
- `feedbacks`: id, user_id (FK), product_id (FK), rating, effect_observed, caused_breakout, feedback_date
- `progress_records`: id, user_id (FK), previous_analysis_id (FK), current_analysis_id (FK), feature_deltas_json, days_elapsed, evaluation_notes

---

### 4. API Specification Proposed
#### Auth & User
- `POST /api/auth/register` - Create new user account
- `POST /api/auth/login` - Login with email & password, return JWT token
- `GET /api/auth/me` - Get current logged-in user profile
- `GET /api/users/profile` & `PUT /api/users/profile` - User profile management
- `GET /api/users/skin-profile` & `PUT /api/users/skin-profile` - Skin profile & allergies

#### Products & Ingredients
- `GET /api/products` - Filtered list of products (category, skin type, active status)
- `GET /api/products/{id}` - Product details with ingredient breakdown & safety rating
- `GET /api/ingredients` - Search ingredients & comedogenic ratings
- `GET /api/categories` - Product categories list

#### Skin Analysis & Image Upload
- `POST /api/skin-analysis/upload` - Upload facial image, run quality checks & AI analysis
- `GET /api/skin-analysis/history` - List past analyses for logged-in user
- `GET /api/skin-analysis/{id}` - Detailed feature breakdown of a specific analysis

#### Context & Recommendations
- `GET /api/context/current` - Fetch UV, Temperature, Humidity for user location
- `POST /api/recommendations/generate` - Run 9-stage recommendation pipeline
- `GET /api/recommendations/latest` - Fetch active AM/PM recommendation
- `GET /api/recommendations/{id}` - Fetch specific recommendation with item explanations

#### Routines, Logs, Progress & Admin
- `GET/POST /api/routines` - Manage user's active skincare routine
- `POST /api/feedback` - Submit product feedback and perceived skin reaction
- `GET /api/progress/comparison` - Compare baseline vs follow-up skin features
- `GET /api/admin/metrics` - Admin platform overview (users, analyses, recommendations)
- `POST/PUT/DELETE /api/admin/products` - Admin product catalog management

---

### 5. Frontend Pages Structure
1. **Public**: Landing Page (`/`), Login (`/login`), Register (`/register`)
2. **User Portal**:
   - Dashboard (`/dashboard`)
   - Skin Assessment (`/analyze`)
   - Analysis Result (`/analysis/:id`)
   - Recommendation & Routines (`/recommendations`)
   - Product Details (`/product/:id`)
   - Progress & Before/After (`/progress`)
   - Skincare Journal & Feedback (`/journal`)
   - User Profile & Settings (`/profile`)
3. **Admin Portal**:
   - Admin Overview (`/admin`)
   - Product Management (`/admin/products`)
   - Ingredient & Safety Management (`/admin/ingredients`)

---

### 6. AI Service Architecture
- **Language**: Python 3.12
- **Framework**: FastAPI with Pydantic validation
- **Modules**:
  - `quality.py`:
    - Laplacian variance for blur detection
    - Brightness and contrast histogram for lighting check
    - Face bounding box aspect ratio & centering check
  - `analyzer.py`:
    - Face detection (Haar Cascade / OpenCV DNN / MediaPipe)
    - Skin patch extraction (Forehead, Cheeks, Chin, Nose)
    - Color space analysis (HSV / LAB) for redness, sebum/shine, hydration index, and texture roughness
    - Output standardized normalized feature vector (0.0 to 1.0)
- **Extensibility**: AI models can be upgraded to PyTorch CNN/ResNet checkpoints without changing Spring Boot API contracts.

---

### 7. Phased Implementation Roadmap
- **Phase 1: Foundation (Current Task)**
  - Folder structure, Docker setup, Spring Boot base with Flyway migrations & JWT auth
  - Python FastAPI AI service with health & quality check endpoints
  - React frontend with Vite, Auth state, and clean modern UI theme
- **Phase 2: Product & Ingredient Knowledge Base + Admin CRUD**
- **Phase 3: Context Module (Weather/UV API) + Storage Module**
- **Phase 4: AI Skin Analysis Integration (Spring Boot <-> FastAPI)**
- **Phase 5: Multi-stage Recommendation Engine Implementation**
- **Phase 6: Routine Management, Daily Usage Logging & Product Feedback**
- **Phase 7: Longitudinal Progress Comparison & Closed-Loop Adaptive Feedback**
- **Phase 8: Comprehensive Testing, Documentation & Production Readiness**
