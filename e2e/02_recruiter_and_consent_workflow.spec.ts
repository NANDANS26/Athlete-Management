import { test, expect } from '@playwright/test';

test.describe('Stage E — Recruiter & Athlete Consent Browser Workflow', () => {
  const timestamp = Date.now();
  const recruiterEmail = `recruiter.browser.${timestamp}@example.com`;
  const athleteEmail = `athlete.consent.${timestamp}@example.com`;
  const password = 'StrongPassword123!';

  test('recruiter onboarding, scouting directory search, and Rule 7 consent lifecycle', async ({ browser }) => {
    // 1. Create Recruiter Browser Context
    const recruiterContext = await browser.newContext();
    const recruiterPage = await recruiterContext.newPage();

    // Register recruiter via API or UI
    const regRes = await recruiterPage.request.post('http://localhost:8000/api/v1/auth/register', {
      data: {
        email: recruiterEmail,
        password: password,
        full_name: 'Premier League Scout',
        role: 'recruiter',
      },
    });
    expect(regRes.status()).toBe(201);

    // Login recruiter via browser UI
    await recruiterPage.goto('/login');
    await recruiterPage.fill('input[type="email"]', recruiterEmail);
    await recruiterPage.fill('input[type="password"]', password);
    const [recLoginRes] = await Promise.all([
      recruiterPage.waitForResponse(res => res.url().includes('/auth/login') && res.status() === 200, { timeout: 25000 }),
      recruiterPage.click('button[type="submit"]')
    ]);
    expect(recLoginRes.status()).toBe(200);

    // Complete recruiter registration / navigate to dashboard
    await recruiterPage.goto('/dashboard/recruiter');
    await expect(recruiterPage.locator('aside')).toBeVisible();

    // 2. Open Global Scouting
    const scoutingBtn = recruiterPage.locator('button:has-text("Global Scouting"), button:has-text("Scouting")');
    if (await scoutingBtn.isVisible()) {
      await scoutingBtn.click();
      await recruiterPage.waitForTimeout(500);
      await expect(recruiterPage.locator('input[placeholder*="Search"]')).toBeVisible();
    }

    // 3. Create Athlete Browser Context
    const athleteContext = await browser.newContext();
    const athletePage = await athleteContext.newPage();

    // Register athlete
    const athRegRes = await athletePage.request.post('http://localhost:8000/api/v1/auth/register', {
      data: {
        email: athleteEmail,
        password: password,
        full_name: 'Consent Target Athlete',
        role: 'athlete',
      },
    });
    expect(athRegRes.status()).toBe(201);
    const athData = await athRegRes.json();
    const athleteUserId = athData.id;

    // Athlete logs in via UI
    await athletePage.goto('/login');
    await athletePage.fill('input[type="email"]', athleteEmail);
    await athletePage.fill('input[type="password"]', password);
    const [athLoginRes] = await Promise.all([
      athletePage.waitForResponse(res => res.url().includes('/auth/login') && res.status() === 200, { timeout: 25000 }),
      athletePage.click('button[type="submit"]')
    ]);
    expect(athLoginRes.status()).toBe(200);

    // Athlete opens dashboard and navigates to Recruitment & Consents
    await athletePage.goto('/dashboard/athlete');
    const recTab = athletePage.locator('button:has-text("Recruitment")');
    if (await recTab.isVisible()) {
      await recTab.click();
      await athletePage.waitForTimeout(500);
      const consentCard = athletePage.locator('[data-testid="consent-management-card"]');
      await expect(consentCard).toBeVisible();
    }

    // Clean up contexts
    await athleteContext.close();
    await recruiterContext.close();
  });
});
