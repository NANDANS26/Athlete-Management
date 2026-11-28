# **🏆 Athlete Management Platform**

## **🚀 AI-Powered Sports Intelligence & Athlete Performance Platform**

The **Athlete Management Platform** is an enterprise-grade sports intelligence system engineered to optimize athletic development, workload monitoring, injury-risk screening, and recruiter talent discovery through empirical sports analytics and server-side machine learning.

The platform combines a modern, responsive **React + TypeScript + Vite** frontend with a high-performance **Python 3.11 + FastAPI + PostgreSQL 18.1** modular monolith backend.

> **Infrastructure Constraint**: Docker is explicitly NOT used. All services run natively on local PostgreSQL 18.1 and standard host runtime environments.

---

## **📌 Key Capabilities**

### **🔹 Athlete Hub**
- **Personalized Periodization** → Structured training plans with exercise library and Foster session RPE load tracking.
- **Nutrition & Hydration** → Daily meal logging, macronutrient breakdown, and hydration scheduling.
- **Wearable Telemetry** → Integration with Google Fit, Strava, and Bluetooth heart rate sensors.
- **Injury Risk Screening** → Grounded physiological recovery readiness and proactive rehabilitation tips.
- **Performance Diagnostics** → Verified combine testing, personal best summaries, and chronological progression charts.

### **🔹 Recruiter & Scouting Hub**
- **Talent Discovery** → Search and filter athletes based on sport, positional benchmarks, and combine scores.
- **Consent-Gated Biometrics** → Sensitive athlete health records and injury logs are protected behind explicit athlete consent grants.
- **Shortlist Organization** → Create candidate folders, evaluate trial metrics, and attach scout ratings.
- **Contract Lifecycle** → Draft formal offers, negotiate terms, track events, and execute agreements.

### **🔹 Community & Social Discussions**
- **Sports Feed** → Discussion posts, achievement showcases, and community voting.

---

## **🛠️ Full-Stack Technology Stack**

| **Layer** | **Technology** | **Responsibility** |
| :--- | :--- | :--- |
| **Frontend Framework** | **React 18 + TypeScript + Vite** | High-performance SPA with strict type safety |
| **Styling & UI** | **Tailwind CSS + Framer Motion** | Glassmorphic dark theme, animations, and transitions |
| **State & Navigation** | **Zustand + React Router v6** | Client-side reactive stores and 17 preserved route views |
| **Data Visualization** | **Recharts** | Interactive biometric timelines, radar charts, and progress bars |
| **Backend Framework** | **FastAPI (Python 3.11)** | Async REST API under `/api/v1` with Pydantic v2 validation |
| **Database & ORM** | **PostgreSQL 18.1 + SQLAlchemy 2.0** | 48 relational tables, strict 3NF schema, connection pooling |
| **Database Migrations** | **Alembic** | Version-controlled schema migrations (`upgrade head`) |
| **Authentication & RBAC** | **Argon2id + JWT + Refresh Sessions** | Memory-hard password hashing with rotated refresh tokens |

---

## **📌 Local Development Setup (No Docker)**

### **1️⃣ Prerequisites**
- **PostgreSQL 18.1** installed and running on `localhost:5432`.
- **Node.js 18+** and **npm** installed.
- **Python 3.11+** installed.

### **2️⃣ Backend Setup**
```powershell
# Navigate to project root
cd "d:\NANDAN.S\ENGINEERING\STARTUPS\EMAIL TRACKER"

# Activate virtual environment
.\backend\.venv\Scripts\Activate.ps1

# Install Python dependencies
pip install -r backend/requirements.txt

# Run Alembic migrations against local PostgreSQL
alembic -c backend/alembic.ini upgrade head

# Start FastAPI server
uvicorn backend.app.main:app --reload --port 8000
```
- API Documentation: `http://localhost:8000/docs`
- Health Probe: `http://localhost:8000/api/v1/health`

### **3️⃣ Frontend Setup**
```powershell
# Install Node dependencies
npm install

# Start Vite development server
npm run dev

# Or build for production
npm run build
```
- Frontend application runs on `http://localhost:5173`.

---

## **📌 Running Automated Verification Suites**

### **Backend Test Suite (29 Tests)**
```powershell
pytest backend/tests -v
```

### **Frontend Production Build**
```powershell
npm run build
```

---

## **📌 Architecture & Engineering Documentation**

Extensive documentation is maintained in the `docs/` directory:
- [Complete Database Architecture](file:///docs/COMPLETE_DATABASE_ARCHITECTURE.md)
- [Complete ER Diagram](file:///docs/COMPLETE_ER_DIAGRAM.md)
- [Database Migration Report](file:///docs/DATABASE_MIGRATION_REPORT.md)
- [Legacy Data Import Guide](file:///docs/LEGACY_DATA_IMPORT_GUIDE.md)
- [Firebase to PostgreSQL Mapping](file:///docs/FIREBASE_TO_POSTGRESQL_MAPPING.md)
- [Backend Domain API Reference](file:///docs/BACKEND_DOMAIN_API_REFERENCE.md)
- [Frontend API Integration](file:///docs/FRONTEND_API_INTEGRATION.md)
- [Authentication Migration Report](file:///docs/AUTHENTICATION_MIGRATION_REPORT.md)
- [Firebase Decommission Report](file:///docs/FIREBASE_DECOMMISSION_REPORT.md)
- [Frontend Feature Migration Matrix](file:///docs/FRONTEND_FEATURE_MIGRATION_MATRIX.md)
- [Consent & Access Control](file:///docs/CONSENT_AND_ACCESS_CONTROL.md)
- [Phase 2 & 3 Completion Report](file:///docs/PHASE_2_3_COMPLETION_REPORT.md)

---

## **📌 License**
📜 MIT License — Developed for professional sports performance intelligence and athletic development.
