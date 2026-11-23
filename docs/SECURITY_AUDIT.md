# Comprehensive Security Audit & Vulnerability Assessment
**Document:** `docs/SECURITY_AUDIT.md`  
**Phase:** 0 — Repository Intelligence & Complete Technical Audit  
**Author:** Principal Software Architect & Technical Auditor  
**Date:** 2026-11-23  

---

## 1. Executive Security Finding Summary

A comprehensive inspection of the Athlete Management codebase revealed **several critical and high-severity security vulnerabilities** that violate production engineering standards and sports privacy regulations (e.g. HIPAA, GDPR Health Data Provisions).

```
Vulnerability Breakdown:
- CRITICAL: Global Unrestricted Access to Athlete Health & Medical Records by Recruiters.
- CRITICAL: OAuth Client Secret Exposed in Frontend Environment Variables (VITE_GOOGLE_FIT_CLIENT_SECRET).
- HIGH: Direct Client-Side Gemini AI API Key Exposure (VITE_GEMINI_API_KEY).
- HIGH: OAuth Tokens and Medical State Stored Unencrypted in Browser LocalStorage.
- MEDIUM: Deprecated JavaScript Dependencies with Known Remote Vulnerabilities (49 CVEs).
```

---

## 2. Deep Dive: Vulnerability Findings

### Vulnerability 1: Global Unrestricted Access to Athlete Health Data (CRITICAL)
- **Location:** `firestore.rules` (Lines 18–21):
  ```javascript
  match /athletes/{userId} {
    allow read, write: if isOwner(userId);
    
    // Allow recruiters to read athlete profiles
    allow read: if isAuthenticated() && 
      exists(/databases/$(database)/documents/recruiters/$(request.auth.uid));
  }
  ```
- **Exploitation Vector:** Any user who registers as a "recruiter" immediately gains read access to the entire `athletes` collection.
- **Sensitive Data Exposed:**
  - `pastInjuries` (e.g. "Torn ACL right knee")
  - `medicalConditions` (e.g. "Asthma, heart arrhythmia")
  - `allergies`
  - Exact body weight, body fat %, muscle mass, resting heart rate
  - Private home city, country, age
- **Impact:** Gross violation of Rule 7 ("Never allow recruiters unrestricted access to athlete health data"). In real-world sports scouting, an unauthorized recruiter knowing an athlete's past injuries can severely damage the athlete's contract negotiations, draft prospects, and privacy.
- **Remediation:** Remove recruiter read permission from the athlete collection. Implement strict, granular consent agreements in PostgreSQL (`athlete_recruiter_access` table). Recruiters may only view public athletic summaries (sport, position, verified performance benchmarks) unless explicit, time-bounded athlete consent is granted for medical data.

---

### Vulnerability 2: OAuth Client Secret Exposed in Frontend Bundle (CRITICAL)
- **Location:** `src/components/services/googleFit.ts` (Lines 25–26, 56–57):
  ```typescript
  const clientId = import.meta.env.VITE_GOOGLE_FIT_CLIENT_ID;
  const clientSecret = import.meta.env.VITE_GOOGLE_FIT_CLIENT_SECRET;
  ```
- **Impact:** Any environment variable prefixed with `VITE_` is compiled into the client-side JavaScript bundle during `vite build`. Anyone who opens the application in Chrome DevTools can inspect the bundle and extract the Google OAuth Client Secret.
- **Remediation:**
  1. Revoke and rotate `VITE_GOOGLE_FIT_CLIENT_SECRET` immediately in Google Cloud Console.
  2. The OAuth 2.0 Authorization Code exchange must occur strictly on the backend:
     - Frontend receives auth `code` via redirect/popup.
     - Frontend forwards `code` to backend `POST /api/v1/integrations/google-fit/callback`.
     - Backend exchanges `code` using `GOOGLE_FIT_CLIENT_SECRET` stored in backend `.env`.
     - Backend stores refresh token encrypted in PostgreSQL.

---

### Vulnerability 3: Direct Client-Side Gemini AI API Key (HIGH)
- **Location:** `src/components/services/gemini.ts` (Line 3), `src/services/gemini.ts` (Line 4), `src/components/Athlete/AIInsights.tsx` (Line 37):
  ```typescript
  const genAI = new GoogleGenerativeAI(import.meta.env.VITE_GEMINI_API_KEY);
  ```
- **Impact:** The Google Gemini API key is downloaded to every user's browser. Malicious actors can extract the key, make automated requests to Gemini 2.0 Flash at the developer's expense, drain quota, or execute unauthorized prompts.
- **Remediation:** Remove `@google/generative-ai` from the frontend. Route all AI interactions through backend endpoints (`/api/v1/ai/nutrition-plan`, `/api/v1/ai/injury-risk`), enforcing rate-limiting, user authentication, and prompt validation.

---

### Vulnerability 4: Unsafe Token Storage in LocalStorage (HIGH)
- **Location:** `src/components/services/googleFit.ts` (Lines 44–45):
  ```typescript
  localStorage.setItem('googleFitToken', data.access_token);
  localStorage.setItem('googleFitRefreshToken', data.refresh_token);
  ```
- **Impact:** Storing OAuth refresh tokens in `localStorage` makes them accessible to any script executing in the document origin (vulnerable to Cross-Site Scripting / XSS).
- **Remediation:** OAuth refresh tokens must never be sent to or stored in client storage. Store encrypted tokens in backend database records associated with the user's account.

---

## 3. Security Hardening Roadmap

| Priority | Remediation Action | Status |
|:---:|:---|:---:|
| **P0** | Revoke exposed Google Fit Client Secret & Gemini API Key | Pending User Key Rotation |
| **P0** | Introduce Python FastAPI backend to terminate all external API secrets | **Phase 1 (In Progress)** |
| **P0** | Enforce RBAC (Athlete, Recruiter, Admin) at the backend API gateway | **Phase 1 (In Progress)** |
| **P1** | Implement PostgreSQL consent grant table for Recruiter-Athlete data access | Phase 2 |
| **P1** | Add backend audit logging for all recruiter access attempts | **Phase 1 (In Progress)** |
| **P2** | Audit and upgrade deprecated npm packages (`request`, `uuid`) | Phase 2 |
