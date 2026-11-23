# Technical Debt and Architectural Risks
**Document:** `docs/TECHNICAL_DEBT_AND_RISKS.md`  
**Phase:** 0 — Repository Intelligence & Complete Technical Audit  
**Author:** Principal Software Architect & Technical Auditor  
**Date:** 2026-11-23  

---

## 1. Technical Debt Inventory

| Category | Debt Item | Discovered Location | Impact |
|:---|:---|:---|:---|
| **Simulation** | Random telemetry masquerading as real data | `src/components/services/wearableStore.ts` (`generateRandomMetrics()`) | Misleads athletes with synthetic heart rate (60-100), steps, and calories. Destroys trust. |
| **Simulation** | Random comparison rankings | `src/components/Athlete/LiveComparison.tsx` (`getRandomValue()`) | Leaderboards, peer averages, and elite metrics are randomly generated on each render. |
| **Data Silo** | Disconnected 48 KB static JSON | `src/components/config/athlete.json` | Recruiter views do not display real registered athletes. Real athletes never get discovered. |
| **Architecture** | Duplicate service files | `src/services/gemini.ts` vs `src/components/services/gemini.ts` | Dead/legacy code creates developer confusion; updates in one file miss the other. |
| **Architecture** | Duplicate utility files | `src/components/utils/googleFit.ts` vs `src/components/services/googleFit.ts` | Overlapping logic and inconsistent interfaces for Google Fit endpoints. |
| **Code Quality** | Brittle regex parsing for AI responses | `cleanGeminiResponse()` in `gemini.ts` | Relies on regex `replace(/```json/g, "")`; fails on malformed model outputs, triggering fallback mocks. |
| **Testing** | Zero automated tests | Entire repository | No Jest, Vitest, Cypress, or Pytest test suites. Any refactoring risks silent regressions. |
| **Build** | Broken ESLint configuration | `eslint.config.js` | Missing `typescript-eslint` package stops CI/CD linting with `ERR_MODULE_NOT_FOUND`. |
| **Dependencies** | Conflicting particle packages | `package.json` | 4 different packages for tsparticles v2 and v3 generate 40+ npm deprecation warnings. |

---

## 2. Risk Matrix & Impact Assessment

```mermaid
quadrantChart
    title Technical Risk Assessment Matrix
    x-axis Low Likelihood --> High Likelihood
    y-axis Minor Impact --> Critical Impact
    quadrant-1 High Risk (Immediate Action)
    quadrant-2 Critical Risk (Emergency Remediation)
    quadrant-3 Low Risk (Monitor)
    quadrant-4 Moderate Risk (Scheduled Fix)
    "Recruiter Global Health Access": [0.95, 0.95]
    "VITE_GOOGLE_FIT_CLIENT_SECRET Exposure": [0.90, 0.90]
    "Client-Side Gemini API Key Drain": [0.85, 0.80]
    "Simulated Random Metrics": [0.98, 0.70]
    "Broken ESLint Configuration": [0.90, 0.40]
    "Zero Automated Test Coverage": [0.80, 0.75]
    "Disconnected Static JSON (athlete.json)": [0.95, 0.65]
    "Vulnerable npm Dependencies": [0.70, 0.60]
```

---

## 3. Risk Mitigation Plan

1. **Immediate Backend Isolation (Phase 1):**
   Deploy a modular FastAPI backend that isolates all API keys, database credentials, and OAuth secrets in a secured server environment.
2. **Zero-Secret Frontend:**
   Refactor frontend to only communicate with relative or configured backend endpoints (`/api/v1/*`), removing `VITE_GOOGLE_FIT_CLIENT_SECRET` and `VITE_GEMINI_API_KEY`.
3. **Structured Entity Modeling (Phase 2):**
   Replace static `athlete.json` by seeding development databases with schema-validated relational athlete fixtures, and wiring the Recruiter search UI to live SQL queries.
4. **Automated Testing Suite (Phase 1 & Onward):**
   Establish comprehensive backend tests for authentication, database transactions, session management, and role authorization using `pytest` and `httpx`.
