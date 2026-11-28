# Local Development Environment Setup Guide
**Document:** `docs/LOCAL_DEVELOPMENT_SETUP.md`  
**Phase:** 1 — Backend Architecture & Infrastructure Foundation  
**Author:** Principal Software Architect & DevOps Engineer  
**Date:** 2026-11-23  

---

## 1. System Prerequisites

- **Operating System:** Windows 10/11, macOS, or Linux.
- **Node.js:** v18+ (verified on v24.13.0).
- **Python:** Python 3.11 (verified on Python 3.11.9).
- **PostgreSQL:** Locally installed PostgreSQL (verified on PostgreSQL 18.1).
- **Git:** Version 2.40+.

---

## 2. Database Setup (Local PostgreSQL)

1. Ensure the PostgreSQL service is running on port `5432`:
   ```bash
   # Check service status (Windows)
   netstat -ano | findstr 5432
   ```

2. Create the development and test databases using `psql`:
   ```bash
   psql -U postgres -c "CREATE DATABASE athlete_mgmt;"
   psql -U postgres -c "CREATE DATABASE athlete_mgmt_test;"
   ```

---

## 3. Backend Setup (FastAPI & Python 3.11)

1. Navigate to the repository root and create a Python 3.11 virtual environment:
   ```bash
   # Windows
   py -3.11 -m venv backend/.venv
   .\backend\.venv\Scripts\activate

   # macOS / Linux
   python3.11 -m venv backend/.venv
   source backend/.venv/bin/activate
   ```

2. Install pinned backend dependencies:
   ```bash
   pip install -r backend/requirements.txt
   ```

3. Configure environment settings:
   ```bash
   # Copy the provided template
   cp backend/.env.example backend/.env
   ```
   *Verify that `DATABASE_URL` matches your local PostgreSQL connection string.*

4. Apply Alembic database migrations:
   ```bash
   alembic -c backend/alembic.ini upgrade head
   ```

5. Run the FastAPI development server:
   ```bash
   uvicorn backend.app.main:app --reload --port 8000
   ```
   - OpenAPI Documentation: `http://localhost:8000/docs`
   - Health Probe: `http://localhost:8000/api/v1/health`

---

## 4. Frontend Setup (React + Vite)

1. In the repository root, install npm dependencies:
   ```bash
   npm install
   ```

2. Start the Vite development server:
   ```bash
   npm run dev
   ```
   - Frontend Application: `http://localhost:5173`

---

## 5. Running Automated Tests

Run the backend test suite:
```bash
pytest backend/tests -v
```
All 22 test cases execute against the isolated `athlete_mgmt_test` database.
