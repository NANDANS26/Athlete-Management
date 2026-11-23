# Existing System Architecture & Data Flow Analysis
**Document:** `docs/EXISTING_SYSTEM_ARCHITECTURE.md`  
**Phase:** 0 — Repository Intelligence & Complete Technical Audit  
**Author:** Principal Software Architect & Technical Auditor  
**Date:** 2026-11-23  

---

## 1. High-Level Legacy Architecture

The existing Athlete Management repository runs entirely as a client-side Single Page Application (SPA). There is **no backend server**; business logic, external API integrations, database operations, and AI prompt engineering are executed directly within the browser runtime.

```mermaid
flowchart TD
    User([End User / Browser])
    
    subgraph FrontendApp ["Client Browser Application (React + Vite)"]
        UI["React Component Tree<br/>(Athlete & Recruiter Dashboards)"]
        Store["Zustand Store<br/>(wearable-storage)"]
        LocalStorage["Browser LocalStorage<br/>(OAuth Tokens & Cache)"]
        GeminiClient["@google/generative-ai<br/>Client SDK"]
        FirebaseClient["Firebase Client SDK<br/>(Auth, Firestore, RTDB)"]
    end

    subgraph ExternalCloudServices ["Third-Party Cloud APIs"]
        FirebaseAuth["Firebase Authentication"]
        Firestore["Cloud Firestore DB<br/>(/athletes, /recruiters, /meals)"]
        RTDB["Firebase Realtime DB<br/>(/healthMetrics/{userId})"]
        GeminiAPI["Google Gemini 2.0 Flash API<br/>(Direct Client Key)"]
        GoogleFitAPI["Google Fit REST API<br/>(Client Secret in Browser)"]
        StravaOAuth["Strava OAuth Provider"]
    end

    User --> UI
    UI <--> Store
    Store <--> LocalStorage
    UI --> GeminiClient
    UI --> FirebaseClient

    GeminiClient -->|VITE_GEMINI_API_KEY| GeminiAPI
    FirebaseClient -->|VITE_FIREBASE_*| FirebaseAuth
    FirebaseClient -->|Direct SDK reads/writes| Firestore
    FirebaseClient -->|Direct SDK stream| RTDB
    UI -->|VITE_GOOGLE_FIT_CLIENT_SECRET| GoogleFitAPI
    UI -->|Redirect popup| StravaOAuth
```

---

## 2. Legacy Data Flow & Interaction Pathways

### A. Authentication & Onboarding Flow
1. User enters credentials in `Login.tsx` or `SignUp.tsx`.
2. Browser issues direct network requests to Google Identity Toolkit (`https://identitytoolkit.googleapis.com/...`).
3. Upon authentication, `checkUserRegistration` in the client executes Firestore `getDoc` against:
   - `/athletes/{uid}`
   - `/recruiters/{uid}`
4. Based on document fields (`onboardingCompleted`, `scheduleSet`, `journeyStartDate`), the client executes React Router redirects.

### B. Health & Wearable Telemetry Flow
1. User visits `/dashboard/athlete` (Wearable Sync tab).
2. The browser attempts to read `googleFitToken` from `localStorage`.
3. If absent or expired, the browser calls `https://oauth2.googleapis.com/token` directly, sending `VITE_GOOGLE_FIT_CLIENT_ID` and `VITE_GOOGLE_FIT_CLIENT_SECRET`.
4. If tokens are unavailable or third-party devices are selected, the application calls `generateRandomMetrics()`, populating fake heart rates (60–100 BPM), calories, and steps using `Math.random()`.
5. These simulated metrics are then pushed into Firebase Realtime Database at `/healthMetrics/{userId}`.

### C. Artificial Intelligence & Nutrition Planning Flow
1. In `AthleteOnboarding.tsx`, `Nutrition.tsx`, and `InjuryPrevention.tsx`, the client imports `GoogleGenerativeAI`.
2. The browser initiates HTTPS calls directly to `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key=...`.
3. Prompts ask for JSON structures. A client utility (`cleanGeminiResponse`) strips markdown code fences (` ```json `) and parses the text into React state.
4. If an error occurs (network failure, invalid key, rate limit), the code falls back to hardcoded default values (e.g. `sprintSpeed: "+8%"`).

---

## 3. Structural Architectural Weaknesses

1. **Zero Backend Abstraction (BaaS Direct Binding):**
   The application has no mediation layer. The frontend directly controls database schema, collection names, and document queries. Any user who inspects network traffic can forge or modify document fields.
2. **Missing Transaction Boundaries:**
   Creating an athlete requires updates across multiple collections and databases (Firestore `athletes`, Realtime Database `healthMetrics`). Without server-side atomic transactions, network interruptions leave users in orphaned, semi-registered states.
3. **No Centralized Authorization Enforcement:**
   Role checks (`isOwner`, `recruiter`) rely solely on Firestore rules, which are currently misconfigured to grant all authenticated recruiters global read access to all athlete profiles.
4. **Unshielded Third-Party Rate Limits and Costs:**
   Every client instance calls the Gemini API directly. Malicious users or script loops can exhaust quotas, cause unexpected cloud bills, or trigger denial-of-service across the application.
5. **Lack of Analytical Pipeline:**
   Sports analytics, talent discovery, and injury risk assessments require multi-table aggregations, vector similarity, and machine learning models. A client-side NoSQL database cannot scale to real-time athlete comparisons or global scouting across thousands of players.
