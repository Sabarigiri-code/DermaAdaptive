# Context-Aware Adaptive Personalized Skincare Recommendation System

> **Final Year Engineering Project & Production-Ready Software System**

---

## 1. System Overview
DermaAdaptive is a personalized skincare recommendation platform that moves beyond static recommendation lists by closing the feedback loop through:
- **Computer Vision Facial Assessment**: Image quality verification, face region localization, and quantitative skin feature extraction (hydration, oiliness, redness, pores/texture).
- **Environmental Context Awareness**: Real-time integration of ambient UV index, temperature, humidity, and weather conditions.
- **Dynamic Safety Filtering**: Strict ingredient exclusions based on known allergies, comedogenic ratings, and irritancy scores.
- **Closed-Loop Longitudinal Progress**: Tracking quantitative skin-metric deltas over time from follow-up assessments to dynamically adjust recommendation rankings.

---

## 2. Architecture & Components

```
+-----------------------------------------------------------+
|               React (Vite) Frontend SPA                   |
|              - Port: 3000 (Dev) / 80 (Docker)             |
+-----------------------------+-----------------------------+
                              | REST / JSON (JWT)
                              v
+-----------------------------------------------------------+
|              Spring Boot 3 Backend Service                |
|              - Port: 8080                                 |
|              - Java 17, Spring Security 6, JPA, Flyway    |
+--------------+-----------------------------+--------------+
               |                             |
     Internal  | REST                        | JPA / Hibernate
               v                             v
+-----------------------------+   +-------------------------+
|   Python FastAPI AI Engine  |   |    MySQL 8.4 Database   |
|   - Port: 8000              |   |    - Port: 3306         |
|   - OpenCV, Pillow, NumPy   |   |    - Flyway Migrations  |
+-----------------------------+   +-------------------------+
```

---

## 3. Quick Start Setup

### Option A: Complete System with Docker Compose (Recommended)
From the project root:
```bash
# 1. Copy environment template
cp .env.example .env

# 2. Launch all 4 services (MySQL, AI Service, Backend, Frontend)
docker compose up --build -d

# 3. View running services
docker compose ps
```
- Frontend UI: `http://localhost:3000`
- Backend API Docs (Swagger): `http://localhost:8080/swagger-ui.html`
- AI Microservice Docs: `http://localhost:8000/docs`
- Health Checks:
  - Backend: `http://localhost:8080/api/health`
  - AI Service: `http://localhost:8000/health`

---

### Option B: Native Local Development

#### 1. Database (MySQL 8.4)
Create the database:
```sql
CREATE DATABASE skincare_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

#### 2. AI Service (Python FastAPI)
```bash
cd ai-service
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

#### 3. Backend Service (Spring Boot 3)
```bash
cd backend
# Using Maven wrapper or local Maven:
mvn clean spring-boot:run
```

#### 4. Frontend Application (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000` in your web browser.

---

## 4. Environment Variables Reference
| Variable | Default Value | Description |
|---|---|---|
| `DB_HOST` | `localhost` | MySQL host address |
| `DB_PORT` | `3306` | MySQL port |
| `DB_NAME` | `skincare_db` | Relational database schema name |
| `DB_USERNAME` | `root` | Database username |
| `DB_PASSWORD` | `root` | Database user password |
| `SERVER_PORT` | `8080` | Spring Boot REST API port |
| `JWT_SECRET` | 256-bit Hex Key | Secret key used for signing JWT tokens |
| `JWT_EXPIRATION_MS` | `86400000` (24h) | JWT validity duration in milliseconds |
| `AI_SERVICE_URL` | `http://localhost:8000` | URL of the internal Python AI service |
| `FRONTEND_PORT` | `3000` | React web application port |

---

## 5. Security & Boundary Notice
- **Authentication**: Stateless Bearer JWT tokens with BCrypt password hashing.
- **Clinical Boundary**: This system is strictly an academic, cosmetic wellness decision-support tool. It does not provide medical diagnosis or dermatological prescriptions.
