# API Contracts and Endpoint Reference
**Document:** `docs/API_CONTRACTS.md`  
**Phase:** 1 — Backend Architecture & Infrastructure Foundation  
**Author:** Principal Software Architect & API Engineer  
**Date:** 2026-11-23  

---

## 1. Global API Conventions

- **Base URL:** `/api/v1`
- **Request Format:** `application/json`
- **Response Format:** `application/json`
- **Authentication Header:** `Authorization: Bearer <access_token>`
- **Response Tracking Headers:**
  - `X-Correlation-ID`: Unique request tracking UUID.
  - `X-Process-Time`: Server processing latency (e.g. `0.0124s`).

---

## 2. Health & Readiness Endpoints

### `GET /api/v1/health`
Liveness check indicating the process is alive.

**Response `200 OK`:**
```json
{
  "status": "online",
  "app": "Athlete Management Platform API",
  "environment": "development",
  "timestamp": "2026-11-23T18:30:00.000000Z"
}
```

### `GET /api/v1/health/ready`
Readiness check verifying live PostgreSQL connection.

**Response `200 OK` (Healthy):**
```json
{
  "ready": true,
  "database": {
    "connected": true,
    "status": "healthy"
  },
  "timestamp": "2026-11-23T18:30:00.000000Z"
}
```

---

## 3. Authentication & Identity Endpoints

### `POST /api/v1/auth/register`
Registers a new athlete or recruiter account.

**Request Body:**
```json
{
  "email": "alex.runner@example.com",
  "password": "SecurePassword123!",
  "full_name": "Alex Runner",
  "role": "athlete"
}
```

**Response `201 Created`:**
```json
{
  "id": "e0b9b3e1-7789-4d6f-9988-123456789abc",
  "email": "alex.runner@example.com",
  "full_name": "Alex Runner",
  "roles": ["athlete"],
  "is_active": true,
  "is_verified": false,
  "created_at": "2026-11-23T18:30:00.000000Z"
}
```

**Error Responses:**
- `409 Conflict`: Email already registered.
- `422 Unprocessable Entity`: Password < 8 characters, invalid email, or invalid role.

---

### `POST /api/v1/auth/login`
Authenticates user and returns JWT token pair.

**Request Body:**
```json
{
  "email": "alex.runner@example.com",
  "password": "SecurePassword123!"
}
```

**Response `200 OK`:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

**Error Responses:**
- `401 Unauthorized`: Invalid email or password, or account deactivated.

---

### `POST /api/v1/auth/refresh`
Rotates refresh token and issues a new token pair.

**Request Body:**
```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIs..."
}
```

**Response `200 OK`:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...new...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...new...",
  "token_type": "bearer",
  "expires_in": 1800
}
```

**Error Responses:**
- `401 Unauthorized`: Token expired, revoked, or signature invalid.

---

### `POST /api/v1/auth/logout`
Revokes an active refresh token session.

**Request Body:**
```json
{
  "refresh_token": "eyJhbGciOiJIUzI1NiIs..."
}
```

**Response `200 OK`:**
```json
{
  "success": true,
  "message": "Session revoked successfully"
}
```

---

### `GET /api/v1/auth/me`
Retrieves authenticated user profile and roles.

**Headers:**
`Authorization: Bearer <access_token>`

**Response `200 OK`:**
```json
{
  "id": "e0b9b3e1-7789-4d6f-9988-123456789abc",
  "email": "alex.runner@example.com",
  "full_name": "Alex Runner",
  "roles": ["athlete"],
  "is_active": true,
  "is_verified": false,
  "created_at": "2026-11-23T18:30:00.000000Z"
}
```

**Error Responses:**
- `401 Unauthorized`: Missing, expired, or invalid Bearer token.
