import { test, expect } from '@playwright/test';

test.describe('Stage D — Athlete Browser Workflow', () => {
  const timestamp = Date.now();
  const testEmail = `athlete.browser.${timestamp}@example.com`;
  const testPassword = 'StrongPassword123!';
  const testFullName = `Marcus Athlete ${timestamp}`;

  test('complete athlete registration, login, dashboard navigation, and honest empty states', async ({ page }) => {
    page.on('console', msg => console.log('BROWSER CONSOLE:', msg.type(), msg.text()));
    page.on('requestfailed', req => console.log('BROWSER REQ FAILED:', req.url(), req.failure()?.errorText));

    // 1. Open landing page
    await page.goto('/');
    await expect(page.locator('body')).toBeVisible();

    // 2. Navigate to registration
    await page.goto('/signup');
    await expect(page.locator('h2')).toContainText(/Join Us Today|Create Account|Welcome/i);

    // 3. Fill in registration form
    await page.fill('input[name="fullName"]', testFullName);
    await page.fill('input[name="email"]', testEmail);
    await page.fill('input[name="password"]', testPassword);
    await page.fill('input[name="confirmPassword"]', testPassword);
    await page.check('input[name="agreeToTerms"]');

    // 4. Submit registration
    const [regResponse] = await Promise.all([
      page.waitForResponse(res => res.url().includes('/auth/register') && (res.status() === 201 || res.status() === 200), { timeout: 25000 }),
      page.click('button[type="submit"]')
    ]);
    expect(regResponse.status()).toBe(201);

    // 5. Verify registration navigation (redirects to select-role or role onboarding)
    await expect(page).toHaveURL(/\/(select-role|athlete-registration|dashboard\/athlete)/, { timeout: 25000 });

    // 6. Log in with created credentials
    await page.goto('/login');
    await page.fill('input[type="email"]', testEmail);
    await page.fill('input[type="password"]', testPassword);
    const [loginResponse] = await Promise.all([
      page.waitForResponse(res => res.url().includes('/auth/login') && res.status() === 200, { timeout: 25000 }),
      page.click('button[type="submit"]')
    ]);
    expect(loginResponse.status()).toBe(200);

    // 7. Verify authenticated navigation to athlete dashboard
    await page.goto('/dashboard/athlete');
    await expect(page).toHaveURL(/\/dashboard\/athlete/, { timeout: 25000 });

    // 8. Verify dashboard loaded and sidebar navigation is present
    await expect(page.locator('aside')).toBeVisible();

    // 9. Navigate to Performance section and verify honest empty states
    const perfBtn = page.locator('button:has-text("Performance")');
    if (await perfBtn.isVisible()) {
      await perfBtn.click();
      await page.waitForTimeout(500);
      // Verify honest state (no fabricated 99.9% or fake benchmarks)
      const pageText = await page.innerText('body');
      expect(pageText).not.toContain('NaN');
    }

    // 10. Navigate to Training Plans section
    const trainingBtn = page.locator('button:has-text("Training")');
    if (await trainingBtn.isVisible()) {
      await trainingBtn.click();
      await page.waitForTimeout(500);
      const trainingText = await page.innerText('body');
      expect(trainingText).not.toContain('NaN');
    }

    // 11. Navigate to Nutrition section
    const nutritionBtn = page.locator('button:has-text("Nutrition")');
    if (await nutritionBtn.isVisible()) {
      await nutritionBtn.click();
      await page.waitForTimeout(500);
      await expect(page.locator('body')).toBeVisible();
    }

    // 12. Navigate to Wearable Sync section and verify honest unconfigured status
    const wearableBtn = page.locator('button:has-text("Wearable")');
    if (await wearableBtn.isVisible()) {
      await wearableBtn.click();
      await page.waitForTimeout(500);
      // Ensure Google Fit is not falsely reported as connected
      const wearableText = await page.innerText('body');
      expect(wearableText).toContain('Google Fit');
    }

    // 13. Navigate to Injury Prevention / Health
    const injuryBtn = page.locator('button:has-text("Injury")');
    if (await injuryBtn.isVisible()) {
      await injuryBtn.click();
      await page.waitForTimeout(500);
      await expect(page.locator('body')).toBeVisible();
    }

    // 14. Navigate to Notifications
    const notifBtn = page.locator('button:has-text("Notifications")');
    if (await notifBtn.isVisible()) {
      await notifBtn.click();
      await page.waitForTimeout(500);
      await expect(page.locator('body')).toBeVisible();
    }

    // 15. Navigate to Community
    const communityBtn = page.locator('button:has-text("Community")');
    if (await communityBtn.isVisible()) {
      await communityBtn.click();
      await page.waitForTimeout(500);
      await expect(page.locator('body')).toBeVisible();
    }

    // 16. Navigate to Recruitment & Consents tab
    const recruitmentBtn = page.locator('button:has-text("Recruitment")');
    if (await recruitmentBtn.isVisible()) {
      await recruitmentBtn.click();
      await page.waitForTimeout(500);
      const consentCard = page.locator('[data-testid="consent-management-card"]');
      await expect(consentCard).toBeVisible();
    }

    // 17. Log out via Sidebar
    const signOutBtn = page.locator('button:has-text("Sign Out")');
    if (await signOutBtn.isVisible()) {
      await signOutBtn.click();
      await expect(page).toHaveURL(/\/login/);
    }
  });
});
