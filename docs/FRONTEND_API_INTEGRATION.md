# Frontend API Integration Guide

## 1. Architecture & Service Layer Structure

The React frontend interacts with the FastAPI backend through a typed, centralized service layer located in `src/services/`.

```
src/services/
├── apiClient.ts           # Central Axios/Fetch client with token management and interceptors
├── authService.ts         # User registration, login, logout, profile caching, JWT management
├── athleteService.ts      # Athlete profile management, onboarding, biometric attributes
├── recruiterService.ts    # Recruiter profile management, organization, search filters
├── performanceService.ts  # Performance record creation, personal best summaries, timeline charts
├── trainingService.ts     # Training plans, scheduled workouts, Foster load completion
├── nutritionService.ts    # Meal logging, daily macronutrient aggregations, hydration tracking
├── healthService.ts       # Physiological telemetry, recovery scores, wearable integrations
├── scoutingService.ts     # Talent search, consent requests, recruiter shortlists, inquiries
├── contractService.ts     # Contract drafting, state transitions, event timelines
├── notificationService.ts # Notifications, preference settings, community discussions
├── aiService.ts           # Server-side ML insights, risk screening, explainable recommendations
└── index.ts               # Re-exports all services for clean component consumption
```

---

## 2. Token Handling & Session Lifecycle

1. **Storage**:
   - Access tokens are stored in `localStorage` under `auth_access_token`.
   - Refresh tokens are stored under `auth_refresh_token`.
   - User profile snapshot is cached under `cached_user_profile` for zero-flicker UI hydration.
2. **Authorization Header**:
   - Every outgoing request via `apiClient.request()` automatically attaches:
     `Authorization: Bearer <auth_access_token>`.
3. **Session Refresh**:
   - If a request encounters a `401 Unauthorized`, `apiClient` attempts token refresh via `/auth/refresh` using the stored refresh token before redirecting to `/login`.
4. **Logout**:
   - `authService.logout()` calls `/auth/logout` to revoke the server-side refresh session, clears local storage tokens, and redirects to `/login`.

---

## 3. Usage Example in React Components

```typescript
import { useState, useEffect } from 'react';
import { performanceService, PerformanceSummary } from '../../services/performanceService';

export const PerformanceWidget = () => {
  const [summary, setSummary] = useState<PerformanceSummary | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadData() {
      try {
        const data = await performanceService.getSummary();
        setSummary(data);
      } catch (err) {
        console.error('Failed to load performance summary:', err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  if (loading) return <div>Loading performance records...</div>;
  if (!summary || summary.personalBests.length === 0) {
    return <div>No performance records logged yet. Take your first test!</div>;
  }

  return (
    <div>
      {summary.personalBests.map(pb => (
        <div key={pb.testName}>
          {pb.testName}: {pb.bestValue} {pb.unit} (Latest: {pb.latestValue} {pb.unit})
        </div>
      ))}
    </div>
  );
};
```
