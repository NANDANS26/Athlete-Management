import { test, expect } from '@playwright/test';

test.describe('Stage F & G — Authentication & Session Security Browser Tests', () => {
  const timestamp = Date.now();
  const validEmail = `security.test.${timestamp}@example.com`;
  const validPassword = 'SecurePassword123!';

  test('incorrect password displays error and prevents authentication', async ({ page }) => {
    await page.goto('/login');
    await page.fill('input[type="email"]', 'nonexistent@test.com');
    await page.fill('input[type="password"]', 'WrongPassword123!');
    await page.click('button[type="submit"]');

    // Error alert should be displayed
    await expect(page.locator('.bg-red-500\\/20')).toBeVisible();
    // URL remains on /login
    expect(page.url()).toContain('/login');
  });

  test('access tokens are NOT persisted in localStorage or sessionStorage', async ({ page }) => {
    // 1. Register and log in
    await page.request.post('http://localhost:8000/api/v1/auth/register', {
      data: {
        email: validEmail,
        password: validPassword,
        full_name: 'Security Athlete',
        role: 'athlete',
      },
    });

    await page.goto('/login');
    await page.fill('input[type="email"]', validEmail);
    await page.fill('input[type="password"]', validPassword);
    const [loginRes] = await Promise.all([
      page.waitForResponse(res => res.url().includes('/auth/login') && res.status() === 200, { timeout: 25000 }),
      page.click('button[type="submit"]')
    ]);
    expect(loginRes.status()).toBe(200);

    // Wait for authenticated navigation
    await page.waitForTimeout(1000);

    // 2. Check localStorage
    const localStorageData = await page.evaluate(() => {
      const items: Record<string, string | null> = {};
      for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        if (key) items[key] = localStorage.getItem(key);
      }
      return items;
    });

    expect(localStorageData['auth_access_token']).toBeFalsy();
    expect(localStorageData['auth_refresh_token']).toBeFalsy();
    expect(localStorageData['athlete_mgmt_token']).toBeFalsy();

    // 3. Check sessionStorage
    const sessionStorageData = await page.evaluate(() => {
      const items: Record<string, string | null> = {};
      for (let i = 0; i < sessionStorage.length; i++) {
        const key = sessionStorage.key(i);
        if (key) items[key] = sessionStorage.getItem(key);
      }
      return items;
    });

    expect(sessionStorageData['auth_access_token']).toBeFalsy();
    expect(sessionStorageData['auth_refresh_token']).toBeFalsy();

    // 4. Check HttpOnly cookies
    const cookies = await page.context().cookies();
    const refreshCookie = cookies.find((c) => c.name === 'refresh_token');
    if (refreshCookie) {
      expect(refreshCookie.httpOnly).toBe(true);
      expect(refreshCookie.sameSite).toBe('Lax');
    }
  });

  test('privilege escalation through registration is rejected by backend', async ({ page }) => {
    const res = await page.request.post('http://localhost:8000/api/v1/auth/register', {
      data: {
        email: `hacker.${Date.now()}@test.com`,
        password: 'Password123!',
        full_name: 'Privilege Escalation Attempt',
        role: 'admin',
      },
    });
    // Server must return HTTP 422 Unprocessable Entity
    expect(res.status()).toBe(422);
  });
});
