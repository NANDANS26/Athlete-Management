# Backend Domain API Reference

## 1. Specification Overview

All platform API endpoints are mounted under the `/api/v1` namespace, served by FastAPI, and validated via Pydantic v2 schemas. Every private endpoint requires an `Authorization: Bearer <access_token>` header.

---

## 2. API Endpoints Catalog

### Authentication & Identity (`/api/v1/auth`, `/api/v1/users`)
- `POST /api/v1/auth/register`: Register new user account with role assignment (`athlete`, `recruiter`, `coach`).
- `POST /api/v1/auth/login`: Authenticate with email/password; returns JWT access token + refresh token.
- `POST /api/v1/auth/refresh`: Rotate refresh token and issue new access token.
- `POST /api/v1/auth/logout`: Revoke active refresh session.
- `GET /api/v1/users/me`: Return authenticated user profile and roles.

### Sports Catalog (`/api/v1/sports`)
- `GET /api/v1/sports`: List all supported sports.
- `GET /api/v1/sports/{sport_id}/positions`: List positional categories for a sport.
- `GET /api/v1/sports/{sport_id}/tests`: List standard athletic testing protocols for a sport.
- `GET /api/v1/sports/exercises/library`: Query the standardized exercise library.

### Performance Intelligence (`/api/v1/performance`)
- `GET /api/v1/performance/records`: Query logged performance test records for current athlete (or target athlete if authorized).
- `POST /api/v1/performance/records`: Log a new verified or self-reported performance test result.
- `GET /api/v1/performance/summary`: Get personal bests, total assessments, and recent test progression.
- `GET /api/v1/performance/timeline`: Get chronological performance metric progression data for dashboard charting.

### Training & Periodization (`/api/v1/training`)
- `GET /api/v1/training/plans`: List microcycle and mesocycle plans.
- `POST /api/v1/training/plans`: Create a new training plan.
- `GET /api/v1/training/sessions`: List scheduled workout sessions.
- `POST /api/v1/training/sessions`: Schedule a new workout session with exercise details.
- `POST /api/v1/training/sessions/{session_id}/complete`: Log completion with actual duration and RPE (computes Foster load score).

### Nutrition & Hydration (`/api/v1/nutrition`)
- `GET /api/v1/nutrition/meals`: Retrieve logged meals for a given date.
- `POST /api/v1/nutrition/meals`: Log a meal with caloric and macronutrient values.
- `DELETE /api/v1/nutrition/meals/{meal_id}`: Remove a meal entry.
- `GET /api/v1/nutrition/daily-summary`: Get daily macronutrient breakdown against targets.
- `POST /api/v1/nutrition/hydration`: Log fluid consumption in milliliters.

### Health, Recovery & Wearables (`/api/v1/health`)
- `GET /api/v1/health/metrics/latest`: Retrieve latest physiological telemetry, sleep duration, and resting heart rate.
- `POST /api/v1/health/recovery`: Record calculated or wearable recovery scores and fatigue levels.
- `GET /api/v1/health/wearables/devices`: List supported wearable devices and integration options.
- `POST /api/v1/health/wearables/connect`: Connect or disconnect a wearable integration (Google Fit, Strava, Apple Health).
- `POST /api/v1/health/wearables/sync`: Trigger manual synchronization with external device telemetry.

### Scouting & Talent Discovery (`/api/v1/scouting`)
- `GET /api/v1/scouting/athletes`: Search and filter athletes with privacy field masking applied for recruiters without active consent.
- `GET /api/v1/scouting/athletes/{athlete_id}`: Inspect detailed athlete scouting profile (enforcing consent verification for health metrics).
- `GET /api/v1/scouting/shortlists`: List recruiter candidate folders.
- `POST /api/v1/scouting/shortlists`: Create a new candidate shortlist.
- `POST /api/v1/scouting/shortlists/{shortlist_id}/athletes`: Add candidate to shortlist with evaluation notes.
- `POST /api/v1/scouting/consent/request`: Recruiter requests access to private athlete health data.
- `POST /api/v1/scouting/consent/{consent_id}/grant`: Athlete grants or revokes recruiter consent.
- `POST /api/v1/scouting/inquiries`: Send a formal recruitment inquiry to an athlete.

### Contracts & Lifecycle (`/api/v1/contracts`)
- `GET /api/v1/contracts`: List contracts for current user (athlete or recruiter).
- `POST /api/v1/contracts`: Draft a new contract offer.
- `PATCH /api/v1/contracts/{contract_id}/status`: Transition contract state (`draft` -> `offer_sent` -> `negotiating` -> `signed` -> `terminated`).
- `GET /api/v1/contracts/{contract_id}/events`: Audit timeline of actions taken on a contract.

### Notifications & Community (`/api/v1/notifications`, `/api/v1/community`)
- `GET /api/v1/notifications`: List in-app notifications for authenticated user.
- `PATCH /api/v1/notifications/{id}/read`: Mark notification as read.
- `POST /api/v1/notifications/read-all`: Mark all notifications as read.
- `GET /api/v1/community/posts`: Query community discussion feed by sport.
- `POST /api/v1/community/posts`: Publish a discussion post.
- `POST /api/v1/community/posts/{post_id}/vote`: Upvote or downvote a community post.

### AI & Sports Intelligence (`/api/v1/ai`)
- `GET /api/v1/ai/insights`: Retrieve server-side machine learning injury risk screening, recovery readiness, and primary training advice.
- `POST /api/v1/ai/insights/{recommendation_id}/dismiss`: Dismiss or action an explainable AI training recommendation.
