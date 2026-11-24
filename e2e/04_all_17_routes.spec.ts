import { test, expect } from '@playwright/test';

const ROUTES = [
  { path: '/', name: 'Landing / Home Page', expectedStatus: 200, isProtected: false },
  { path: '/login', name: 'Authentication Login Portal', expectedStatus: 200, isProtected: false },
  { path: '/signup', name: 'User Onboarding Registration', expectedStatus: 200, isProtected: false },
  { path: '/select-role', name: 'Role Selection Hub', expectedStatus: 200, isProtected: false },
  { path: '/athlete-registration', name: 'Athlete Bio Registration', expectedStatus: 200, isProtected: false },
  { path: '/journey-confirmation', name: 'Athlete Journey Confirmation', expectedStatus: 200, isProtected: false },
  { path: '/schedule-journey', name: 'Athlete Journey Scheduler', expectedStatus: 200, isProtected: false },
  { path: '/athlete-onboarding', name: 'Athlete Onboarding Questionnaire', expectedStatus: 200, isProtected: false },
  { path: '/thank-you', name: 'Onboarding Thank You Page', expectedStatus: 200, isProtected: false },
  { path: '/recruiter-registration', name: 'Recruiter Profile Registration', expectedStatus: 200, isProtected: false },
  { path: '/welcome-recruiter', name: 'Recruiter Welcome Screen', expectedStatus: 200, isProtected: false },
  { path: '/dashboard/athlete', name: 'Athlete Central Dashboard', expectedStatus: 200, isProtected: true },
  { path: '/dashboard/recruiter', name: 'Recruiter Central Dashboard', expectedStatus: 200, isProtected: true },
  { path: '/privacy-policy', name: 'Platform Privacy Policy', expectedStatus: 200, isProtected: false },
  { path: '/terms-and-conditions', name: 'Terms & Conditions', expectedStatus: 200, isProtected: false },
  { path: '/google-fit-callback', name: 'Google Fit OAuth Callback', expectedStatus: 200, isProtected: false },
  { path: '/strava-callback', name: 'Strava OAuth Callback', expectedStatus: 200, isProtected: false },
];

test.describe('Stage H — Route-by-Route Verification (All 17 Routes)', () => {
  for (const route of ROUTES) {
    test(`Route ${route.path} — ${route.name}`, async ({ page }) => {
      const consoleErrors: string[] = [];
      page.on('console', (msg) => {
        if (msg.type() === 'error') {
          consoleErrors.push(msg.text());
        }
      });

      const response = await page.goto(route.path, { waitUntil: 'domcontentloaded' });
      expect(response?.status()).toBe(route.expectedStatus);

      // Verify DOM root renders
      await expect(page.locator('#root')).toBeVisible();

      // Verify no uncaught fatal React crash
      const bodyText = await page.innerText('body');
      expect(bodyText).not.toContain('Cannot read properties of undefined');
      expect(bodyText).not.toContain('ReferenceError:');
    });
  }
});
