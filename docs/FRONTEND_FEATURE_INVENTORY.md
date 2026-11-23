# Frontend Feature Inventory & Page Audit
**Document:** `docs/FRONTEND_FEATURE_INVENTORY.md`  
**Phase:** 0 — Repository Intelligence & Complete Technical Audit  
**Author:** Principal Software Architect & Technical Auditor  
**Date:** 2026-11-23  

---

## 1. Route and Page Inventory

The frontend implements 17 declared routes in `src/App.tsx`, with deep tabbed sub-views embedded in the Athlete and Recruiter dashboards.

| # | Route Path | Component File | Navigation Entry / Purpose | Status |
|---|:---|:---|:---|:---|
| 1 | `/` | `HeroSection`, `Features`, `HowItWorks`, `Testimonials`, `CallToAction`, `Footer` | Public marketing landing page | **FUNCTIONAL** |
| 2 | `/login` | `src/components/auth/Login.tsx` | User login (Email/Pass & Google popup) | **PARTIALLY FUNCTIONAL** |
| 3 | `/signup` | `src/components/auth/SignUp.tsx` | User signup with password strength checker | **PARTIALLY FUNCTIONAL** |
| 4 | `/select-role` | `src/components/home/UserSelection.tsx` | Select between Athlete and Recruiter paths | **FUNCTIONAL** |
| 5 | `/athlete-registration` | `src/components/Registration/AthleteRegistration.tsx` | 4-step wizard for athlete biometrics & sport | **PARTIALLY FUNCTIONAL** |
| 6 | `/journey-confirmation` | `src/components/Registration/JourneyConfirmation.tsx` | Confirmation screen after registration | **FUNCTIONAL** |
| 7 | `/schedule-journey` | `src/components/Registration/ScheduleJourney.tsx` | Date/time picker for training start | **PARTIALLY FUNCTIONAL** |
| 8 | `/athlete-onboarding` | `src/components/Registration/AthleteOnboarding.tsx` | AI generation of initial training & diet | **PARTIALLY FUNCTIONAL** |
| 9 | `/thank-you` | `src/components/Registration/ThankYou.tsx` | Completion celebration & redirect to dashboard | **FUNCTIONAL** |
| 10 | `/recruiter-registration` | `src/components/Registration/RecruiterRegistration.tsx` | Organization and recruiting specialization form | **PARTIALLY FUNCTIONAL** |
| 11 | `/welcome-recruiter` | `src/components/Registration/WelcomeRecruiter.tsx` | Recruiter welcome and quick-start tips | **FUNCTIONAL** |
| 12 | `/dashboard/athlete` | `src/components/Athlete/AthleteDashboard.tsx` | Full Athlete Dashboard (12 tabbed views) | **PARTIALLY FUNCTIONAL** |
| 13 | `/dashboard/recruiter` | `src/components/Recruiter/RecruiterDashboard.tsx` | Full Recruiter Dashboard (6 tabbed views) | **PARTIALLY FUNCTIONAL** |
| 14 | `/google-fit-callback` | `src/components/auth/GoogleFitCallback.tsx` | OAuth callback for Google Fit token exchange | **BROKEN / UNSAFE** |
| 15 | `/strava-callback` | `src/components/auth/StravaCallback.tsx` | OAuth callback popup listener for Strava | **PARTIALLY FUNCTIONAL** |
| 16 | `/privacy-policy` | `src/components/home/PrivacyPolicy.tsx` | Privacy policy static content | **FUNCTIONAL** |
| 17 | `/terms-and-conditions` | `src/components/home/terms-and-conditions.tsx` | Terms of service static content | **FUNCTIONAL** |

---

## 2. Detailed Component & Sub-View Analysis

### A. Authentication & Onboarding Components

#### 1. Login (`src/components/auth/Login.tsx`)
- **Route:** `/login`
- **Purpose:** Authenticates user via Firebase Auth, checks `athletes` and `recruiters` Firestore collections, redirects to appropriate onboarding step or dashboard.
- **State Management:** React local state (`useState`).
- **Data Dependencies:** Firebase Auth (`signInWithEmailAndPassword`, `signInWithPopup`), Firestore (`getDoc`).
- **Status:** **PARTIALLY FUNCTIONAL** (Works when Firebase environment variables are populated, fails when offline or unconfigured).
- **Security Concern:** Firebase client credentials exposed in browser; client-side route redirection based on unverified Firestore reads.
- **Future API Requirement:** `POST /api/v1/auth/login`, `GET /api/v1/auth/me`.

#### 2. SignUp (`src/components/auth/SignUp.tsx`)
- **Route:** `/signup`
- **Purpose:** Creates Firebase Auth user with email/password or Google, enforces password strength.
- **State Management:** React local state.
- **Status:** **PARTIALLY FUNCTIONAL**.
- **Future API Requirement:** `POST /api/v1/auth/register`.

#### 3. Athlete Registration (`src/components/Registration/AthleteRegistration.tsx`)
- **Route:** `/athlete-registration`
- **Purpose:** Collects basic athlete bio, measurements (height, weight, body fat), medical injuries, allergies, training goals, nutrition habits. Writes to `athletes/{userId}` in Firestore.
- **State Management:** 4-step wizard using local state.
- **Status:** **PARTIALLY FUNCTIONAL**.
- **Security Concern:** Sensitive medical and dietary information stored in Firestore document without client encryption or field-level access control.
- **Future API Requirement:** `POST /api/v1/athletes/profile`.

#### 4. Recruiter Registration (`src/components/Registration/RecruiterRegistration.tsx`)
- **Route:** `/recruiter-registration`
- **Purpose:** Collects recruiter organization, recruiter type, experience, age group, region, phone, goals. Writes to `recruiters/{userId}`.
- **State Management:** Multi-step wizard.
- **Status:** **PARTIALLY FUNCTIONAL**.
- **Future API Requirement:** `POST /api/v1/recruiters/profile`.

---

### B. Athlete Dashboard Views (`src/components/Athlete/`)

#### 5. Overview (`src/components/Athlete/Overview.tsx`)
- **Container:** `AthleteDashboard` (Tab: `overview`)
- **Purpose:** Summarizes active goals, performance score, upcoming workouts, calorie breakdown, and quick metric rings.
- **Data Dependencies:** Props `athleteData` + local mock metrics.
- **Status:** **MOCK** (Metrics are computed with static defaults and `Math.random()`).
- **Future API Requirement:** `GET /api/v1/athletes/me/overview`.

#### 6. Wearable Sync (`src/components/Athlete/WearableSync.tsx`)
- **Container:** `AthleteDashboard` (Tab: `wearable`)
- **Purpose:** Connects to Google Fit, Strava, and Bluetooth heart rate monitors; syncs metrics to Firebase Realtime Database.
- **Data Dependencies:** `useWearableStore` (Zustand), `localStorage`, `googleFit.ts`, RTDB `healthMetrics/{userId}`.
- **Status:** **BROKEN / UNSAFE** (Attempts client-side OAuth secret exchange; falls back to `generateRandomMetrics()`).
- **Security Concern:** `VITE_GOOGLE_FIT_CLIENT_SECRET` in frontend code; fake random metrics masquerade as real telemetry.
- **Future API Requirement:** `GET /api/v1/integrations/wearables`, `POST /api/v1/integrations/google-fit/exchange`.

#### 7. Nutrition (`src/components/Athlete/Nutrition.tsx`)
- **Container:** `AthleteDashboard` (Tab: `nutrition`)
- **Purpose:** Daily calorie/macro tracker, water intake logger, meal history, AI nutrition recommendations.
- **Data Dependencies:** Calls `getNutritionSuggestions` from `gemini.ts`.
- **Status:** **PARTIALLY FUNCTIONAL / MOCK** (Meal data stored in component state or Firestore `meals` collection).
- **Future API Requirement:** `GET /api/v1/health/nutrition`, `POST /api/v1/health/meals`.

#### 8. Training Plans (`src/components/Athlete/TrainingPlans.tsx`)
- **Container:** `AthleteDashboard` (Tab: `training`)
- **Purpose:** Displays weekly schedule, exercise cards with sets/reps, completion toggles, workout duration tracking.
- **Data Dependencies:** Reads `trainingPlan` from athlete doc; if missing, invokes Gemini `generateTrainingPlan`.
- **Status:** **PARTIALLY FUNCTIONAL**.
- **Future API Requirement:** `GET /api/v1/training/plans`, `POST /api/v1/training/sessions`.

#### 9. Performance (`src/components/Athlete/Performance.tsx`)
- **Container:** `AthleteDashboard` (Tab: `performance`)
- **Purpose:** Displays line and radar charts of strength, speed, endurance, agility, and historical trend lines.
- **Data Dependencies:** Static mock curves combined with athlete measurements.
- **Status:** **MOCK**.
- **Future API Requirement:** `GET /api/v1/performance/metrics`, `GET /api/v1/performance/history`.

#### 10. Injury Prevention (`src/components/Athlete/InjuryPrevention.tsx`)
- **Container:** `AthleteDashboard` (Tab: `injury`)
- **Purpose:** Interactive body map displaying risk scores for hamstrings, knees, ankles, shoulders; recovery timelines and preventive exercises.
- **Data Dependencies:** Calls `getInjuryRiskAssessment` in Gemini service.
- **Status:** **PARTIALLY FUNCTIONAL / MOCK** (Simulates body parts with hardcoded injury risk coefficients).
- **Future API Requirement:** `GET /api/v1/health/injury-risk`, `POST /api/v1/health/screenings`.

#### 11. Live Comparison (`src/components/Athlete/LiveComparison.tsx`)
- **Container:** `AthleteDashboard` (Tab: `comparison`)
- **Purpose:** Compares athlete against self, peers, and elite benchmarks; displays leaderboard.
- **Data Dependencies:** Imports static `athlete.json` and runs `getRandomValue()`.
- **Status:** **MOCK** (Completely simulated using random numbers).
- **Future API Requirement:** `GET /api/v1/analytics/comparison`, `GET /api/v1/analytics/leaderboard`.

#### 12. Recruitment (`src/components/Athlete/Recruitment.tsx`)
- **Container:** `AthleteDashboard` (Tab: `recruitment`)
- **Purpose:** Visibility toggle for recruiters, active recruiter interest counters, contract inquiries, scout messaging preview.
- **Data Dependencies:** Hardcoded inquiry items in component state.
- **Status:** **MOCK**.
- **Future API Requirement:** `GET /api/v1/scouting/offers`, `PUT /api/v1/athletes/consent/recruiter-access`.

#### 13. AI Insights (`src/components/Athlete/AIInsights.tsx`)
- **Container:** `AthleteDashboard` (Tab: `ai-insights`)
- **Purpose:** Generates motivational quotes, performance predictions (+8% sprint speed, +12% strength), and tactical recommendations.
- **Data Dependencies:** Directly instantiates `GoogleGenerativeAI(VITE_GEMINI_API_KEY)` client-side.
- **Status:** **PARTIALLY FUNCTIONAL / UNSAFE**.
- **Future API Requirement:** `GET /api/v1/ai/insights`.

#### 14. Notifications (`src/components/Athlete/Notifications.tsx`)
- **Container:** `AthleteDashboard` (Tab: `notifications`)
- **Purpose:** Alerts for workouts, recovery alerts, recruiter messages.
- **Status:** **PLACEHOLDER** (Static list).

#### 15. Social (`src/components/Athlete/Social.tsx`)
- **Container:** `AthleteDashboard` (Tab: `social`)
- **Purpose:** Athlete peer feed, achievement sharing, team updates.
- **Status:** **MOCK**.

#### 16. Settings (`src/components/Athlete/Settings.tsx`)
- **Container:** `AthleteDashboard` (Tab: `settings`)
- **Purpose:** Updates personal bio, notification preferences, connected devices.
- **Status:** **PARTIALLY FUNCTIONAL**.

---

### C. Recruiter Dashboard Views (`src/components/Recruiter/`)

#### 17. Athlete Performance Tracking (`src/components/Recruiter/AthletePerformanceTracking.tsx`)
- **Container:** `RecruiterDashboard` (Tab: `performance`)
- **Purpose:** Allows recruiters to browse athlete cards, filter by metrics, view radar comparison charts and physical benchmarks.
- **Data Dependencies:** Reads `athlete.json` statically.
- **Status:** **MOCK** (Does not query live Firestore or backend database).
- **Security Concern:** In full production, recruiters must not view private health data without consent tokens.
- **Future API Requirement:** `GET /api/v1/scouting/athletes`.

#### 18. Contract Management (`src/components/Recruiter/ContractManagement.tsx`)
- **Container:** `RecruiterDashboard` (Tab: `contracts`)
- **Purpose:** Draft contracts (Professional, Scholarship, Endorsement), set salary, duration, and negotiate terms.
- **Data Dependencies:** Local component state.
- **Status:** **MOCK / PLACEHOLDER**.
- **Future API Requirement:** `POST /api/v1/contracts`, `GET /api/v1/contracts`.

#### 19. Recruiter AI Insights (`src/components/Recruiter/AiInsights.tsx`)
- **Container:** `RecruiterDashboard` (Tab: `ai-insights`)
- **Purpose:** Highlights rising stars, draft predictions, and talent recommendations.
- **Status:** **MOCK** (Simulated recommendation cards).
- **Future API Requirement:** `GET /api/v1/ai/scouting-recommendations`.

#### 20. Global Scouting (`src/components/Recruiter/GlobalScouting.tsx`)
- **Location:** `src/components/Recruiter/GlobalScouting.tsx` (667 lines)
- **Status:** **PLACEHOLDER / ORPHANED** (Feature-rich radar and filter UI that is currently unlinked from `RecruiterDashboard.tsx` menu items).
- **Future Action:** Re-integrate into Recruiter Dashboard once backed by the PostgreSQL scouting API.

#### 21. Community Page (`src/components/Community/CommunityPage.tsx`)
- **Container:** `RecruiterDashboard` (Tab: `community`)
- **Purpose:** Public sports feeds, federation announcements, club registrations, interactive polls.
- **Status:** **MOCK**.

---

## 3. Summary Classification Matrix

| Feature Classification | Component Count | Percentage |
|:---|:---:|:---:|
| **FUNCTIONAL** (Working static/UI or navigation flows) | 7 | 19.4% |
| **PARTIALLY FUNCTIONAL** (Tied to Firebase or Gemini API) | 13 | 36.1% |
| **MOCK** (Hardcoded mock data / random number generation) | 11 | 30.6% |
| **PLACEHOLDER / ORPHANED** (Unconnected components) | 3 | 8.3% |
| **BROKEN / UNSAFE** (Client-side secrets / broken flows) | 2 | 5.6% |
| **TOTAL INVENTORIED COMPONENTS** | **36** | **100.0%** |
