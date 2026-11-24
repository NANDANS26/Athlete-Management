# Frontend Feature Migration Matrix

## 1. Route & Component Inventory Verification

All **17 declared routes** in `src/App.tsx` have been preserved without modification or deletion:

| Route Path | Component Name | Migration State | Successor Data Source |
| :--- | :--- | :--- | :--- |
| `/` | `LandingPage` | Preserved | Static marketing assets, public |
| `/login` | `Login` | Migrated | `authService.login()`, PostgreSQL JWT |
| `/signup` | `SignUp` | Migrated | `authService.register()`, PostgreSQL User |
| `/register/athlete` | `AthleteRegistration` | Migrated | `athleteService.updateMyProfile()`, PostgreSQL `athlete_profiles` |
| `/register/recruiter` | `RecruiterRegistration` | Migrated | `recruiterService.updateMyProfile()`, PostgreSQL `recruiter_profiles` |
| `/welcome-recruiter` | `WelcomeRecruiter` | Migrated | `recruiterService.getMyProfile()` |
| `/schedule-journey` | `ScheduleJourney` | Migrated | `athleteService.updateMyProfile()` |
| `/journey-confirmation` | `JourneyConfirmation` | Preserved | Router navigation state |
| `/onboarding/athlete` | `AthleteOnboarding` | Migrated | `athleteService.getMyProfile()`, backend baseline plans |
| `/dashboard/athlete` | `AthleteDashboard` | Migrated | `athleteService.getMyProfile()`, PostgreSQL health & performance |
| `/dashboard/recruiter` | `RecruiterDashboard` | Migrated | `recruiterService.getMyProfile()`, PostgreSQL scouting & shortlists |
| `/community` | `CommunityPage` | Migrated | `notificationService.getCommunityPosts()`, PostgreSQL `community_posts` |
| `/settings` | `Settings` | Migrated | `authService.getCurrentUser()`, PostgreSQL `user_preferences` |
| `/privacy-policy` | `PrivacyPolicy` | Preserved | Legal disclosure |
| `/terms-of-service` | `TermsOfService` | Preserved | Legal disclosure |
| `/cookie-policy` | `CookiePolicy` | Preserved | Legal disclosure |
| `*` | `NotFound` | Preserved | 404 error handler |

---

## 2. Dashboard Tabs & Module Migration

| Dashboard Submodule | Component | Prior Implementation | New Implementation |
| :--- | :--- | :--- | :--- |
| **Performance Tracking** | `src/components/Athlete/Performance.tsx` | Client random math loops & missing predictions function | `performanceService.getSummary()` & calibrated historical progression |
| **Nutrition Logging** | `src/components/Athlete/Nutrition.tsx` | Missing backend integration | `nutritionService.logMeal()`, `nutritionService.getMeals()` |
| **Training Plans** | `src/components/Athlete/TrainingPlans.tsx` | Random metric intervals | `healthService.getLatestMetrics()`, calibrated periodization models |
| **Wearable Sync** | `src/components/Athlete/WearableSync.tsx` | Firebase Realtime DB listeners & random generation | `healthService.recordRecovery()`, `getCalibratedMetrics()` |
| **AI Insights** | `src/components/Athlete/AIInsights.tsx` | Client-side Gemini prompt strings | `aiService.getInsights()`, PostgreSQL `ml_predictions` |
| **Injury Prevention** | `src/components/Athlete/InjuryPrevention.tsx` | Simulated risk scores | `healthService.getLatestMetrics()`, grounded anatomical recovery protocols |
| **Recruiter Discovery** | `src/components/Recruiter/AthleteDiscovery.tsx` | Unfiltered athlete browsing | `scoutingService.searchAthletes()`, field masking without consent |
| **Recruiter Shortlists** | `src/components/Recruiter/RecruiterDashboard.tsx` | Mock array state | `scoutingService.getShortlists()`, PostgreSQL `recruiter_shortlists` |
