import { expect, test } from '@playwright/test';

for (const role of ['STUDENT', 'EDUCATOR']) {
  test(`${role.toLowerCase()} submits Markdown with a pasted screenshot and deletes it`, async ({ page }, testInfo) => {
    if (role === 'EDUCATOR') await page.setViewportSize({ width: 390, height: 900 });
    const email = process.env[`PLAYTEST_${role}_EMAIL`];
    const password = process.env[`PLAYTEST_${role}_PASSWORD`];
    expect(email, `Missing PLAYTEST_${role}_EMAIL in .env.playtest.local`).toBeTruthy();
    expect(password, `Missing PLAYTEST_${role}_PASSWORD in .env.playtest.local`).toBeTruthy();
    await page.goto('/login');
    await page.getByLabel('Email', { exact: true }).fill(email!);
    await page.getByLabel('Password', { exact: true }).fill(password!);
    await page.locator('form').getByRole('button', { name: 'Log In', exact: true }).click();
    await expect(page.getByRole('link', { name: 'Feedback', exact: true })).toBeVisible();
    await page.getByRole('link', { name: 'Feedback', exact: true }).click();
    const marker = `PLAYTEST ${role} ${Date.now()}`;
    await page.getByRole('combobox', { name: 'Category', exact: true }).selectOption('bug');
    await expect(page.getByText(/Something is broken/)).toBeVisible();
    const editor = page.getByRole('textbox', { name: 'What would you like us to know?' });
    await editor.fill(`## ${marker}\n\n**Steps to reproduce**`);
    await editor.evaluate(element => {
      const bytes = Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aD1sAAAAASUVORK5CYII='), character => character.charCodeAt(0));
      const clipboardData = new DataTransfer();
      clipboardData.items.add(new File([bytes], 'screenshot.png', { type: 'image/png' }));
      element.dispatchEvent(new ClipboardEvent('paste', { bubbles: true, cancelable: true, clipboardData }));
    });
    const preview = page.getByRole('region', { name: 'Feedback preview' });
    await expect(preview.getByRole('heading', { name: marker })).toBeVisible();
    await expect(preview.getByRole('img')).toBeVisible();
    await expect(editor).toBeVisible();
    await expect(page.getByRole('img')).toHaveCount(1);
    await page.getByRole('button', { name: 'Submit feedback', exact: true }).click();
    await expect(page.getByRole('status').filter({ hasText: 'Thanks!' })).toBeVisible();
    await page.reload();
    await page.getByRole('tab', { name: 'My feedback' }).click();
    await page.getByRole('button').filter({ hasText: marker }).click();
    const details = page.getByRole('article');
    await expect(details.getByRole('heading', { name: marker })).toBeVisible();
    await expect(details.getByRole('img')).toBeVisible();
    await page.getByRole('button', { name: 'Delete feedback', exact: true }).click();
    await page.screenshot({ path: testInfo.outputPath('delete-confirmation.png'), fullPage: true });
    await page.getByRole('button', { name: 'Cancel', exact: true }).click();
    await expect(details).toBeVisible();
    await page.getByRole('button', { name: 'Delete feedback', exact: true }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click();
    await expect(page.getByRole('button').filter({ hasText: marker })).toHaveCount(0);
  });
}

test('admin combines and clears server-side filters', async ({ page }, testInfo) => {
  const email = process.env.PLAYTEST_ADMIN_EMAIL;
  const password = process.env.PLAYTEST_ADMIN_PASSWORD;
  expect(email, 'Missing PLAYTEST_ADMIN_EMAIL').toBeTruthy();
  expect(password, 'Missing PLAYTEST_ADMIN_PASSWORD').toBeTruthy();
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(email!);
  await page.getByLabel('Password', { exact: true }).fill(password!);
  await page.locator('form').getByRole('button', { name: 'Log In', exact: true }).click();
  await expect(page.getByRole('link', { name: 'Feedback', exact: true })).toBeVisible();
  await page.goto('/admin/feedback');
  await page.getByRole('combobox', { name: 'Category', exact: true }).selectOption('bug');
  const request = page.waitForResponse(response => response.url().includes('/admin/feedback?') && response.url().includes('addressed=false'));
  await page.getByRole('combobox', { name: 'Addressed', exact: true }).selectOption('false');
  expect((await request).ok()).toBeTruthy();
  await expect(page.getByRole('combobox', { name: 'Category', exact: true })).toHaveValue('bug');
  await expect(page.getByText("Loading feedback…", { exact: true })).toHaveCount(0);
  for (const width of [390, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: testInfo.outputPath(`admin-filters-${width}.png`), fullPage: true });
  }
  await page.getByRole('button', { name: 'Clear filters' }).click();
  await expect(page.getByRole('combobox', { name: 'Category', exact: true })).toHaveValue('');
  await expect(page.getByRole('combobox', { name: 'Addressed', exact: true })).toHaveValue('');
});

async function signIn(page: import('@playwright/test').Page, role: string) {
  const email = process.env[`PLAYTEST_${role}_EMAIL`];
  const password = process.env[`PLAYTEST_${role}_PASSWORD`];
  if (!email || !password) throw new Error(`Missing local ${role} credentials`);
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.locator('form').getByRole('button', { name: 'Log In', exact: true }).click();
  await expect(page.getByRole('link', { name: 'Feedback', exact: true })).toBeVisible();
}

test('failed upload preserves the draft and permits retry', async ({ page }) => {
  await signIn(page, 'STUDENT');
  await page.getByRole('link', { name: 'Feedback', exact: true }).click();
  const marker = `PLAYTEST upload retry ${Date.now()}`;
  const editor = page.getByRole('textbox', { name: 'What would you like us to know?' });
  await editor.fill(marker);
  await page.getByLabel('Screenshots', { exact: true }).setInputFiles({
    name: 'screen.png', mimeType: 'image/png',
    buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aD1sAAAAASUVORK5CYII=', 'base64'),
  });
  await page.route('**/feedback/with-images', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'Image upload unavailable. Please try again.' }) }));
  await page.getByRole('button', { name: 'Submit feedback', exact: true }).click();
  await expect(page.getByRole('alert')).toHaveText('Image upload unavailable. Please try again.');
  await expect(editor).toHaveValue(new RegExp(marker));
  await expect(page.getByRole('button', { name: 'Remove image 1' })).toBeVisible();
  await page.unroute('**/feedback/with-images');
  await page.getByRole('button', { name: 'Submit feedback', exact: true }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Thanks!' })).toBeVisible();
  await page.getByRole('button').filter({ hasText: marker }).click();
  await page.getByRole('button', { name: 'Delete feedback', exact: true }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Delete', exact: true }).click();
  await expect(page.getByRole('button').filter({ hasText: marker })).toHaveCount(0);
});

test('feedback and screenshots reject another user and anonymous access', async ({ request }) => {
  async function token(role: string) {
    const response = await request.post('http://127.0.0.1:9099/identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=local-test', { data: { email: process.env[`PLAYTEST_${role}_EMAIL`], password: process.env[`PLAYTEST_${role}_PASSWORD`], returnSecureToken: true } });
    expect(response.status()).toBe(200);
    return (await response.json()).idToken as string;
  }
  const owner = { Authorization: `Bearer ${await token('STUDENT')}` };
  const other = { Authorization: `Bearer ${await token('EDUCATOR')}` };
  const created = await request.post('http://127.0.0.1:8000/feedback/with-images', { headers: owner, multipart: { description: `PLAYTEST ownership ${Date.now()}`, images: { name: 'screen.png', mimeType: 'image/png', buffer: Buffer.from('image') } } });
  expect(created.status()).toBe(201);
  const item = await created.json();
  const url = `http://127.0.0.1:8000/feedback/${item.id}`;
  try {
    expect((await request.get(url, { headers: other })).status()).toBe(404);
    expect((await request.delete(url, { headers: other })).status()).toBe(404);
    expect((await request.get(`${url}/attachments/${item.attachments[0].id}`, { headers: other })).status()).toBe(404);
    expect([401, 403]).toContain((await request.delete(url)).status());
    expect([401, 403]).toContain((await request.get(url)).status());
    expect((await request.get('http://127.0.0.1:8000/admin/feedback', { headers: other })).status()).toBe(403);
    expect((await request.get(url, { headers: owner })).status()).toBe(200);
  } finally {
    expect((await request.delete(url, { headers: owner })).status()).toBe(204);
  }
});

for (const width of [390, 1440]) {
  test(`feedback layout at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 900 });
    await signIn(page, 'STUDENT');
    await page.getByRole('link', { name: 'Feedback', exact: true }).click();
    await page.getByRole('textbox', { name: 'What would you like us to know?' }).fill('## PLAYTEST layout\n\nDetailed feedback with **Markdown**.');
    await expect(page.getByRole('heading', { name: 'PLAYTEST layout' })).toBeVisible();
    const editorBox = await page.getByRole('textbox', { name: 'What would you like us to know?' }).boundingBox();
    const previewBox = await page.getByRole('region', { name: 'Feedback preview' }).boundingBox();
    expect(editorBox).toBeTruthy();
    expect(previewBox).toBeTruthy();
    if (width >= 768) expect(previewBox!.x).toBeGreaterThan(editorBox!.x + editorBox!.width);
    else expect(previewBox!.y).toBeGreaterThan(editorBox!.y);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    await page.screenshot({ path: testInfo.outputPath(`feedback-${width}.png`), fullPage: true });
    const editor = page.getByRole('textbox', { name: 'What would you like us to know?' });
    await editor.fill(Array.from({ length: 70 }, (_, index) => `Paragraph ${index}: Detailed feedback with **Markdown**.`).join('\n\n'));
    const preview = page.getByRole('region', { name: 'Feedback preview' });
    const scroll = await preview.evaluate(element => {
      const pageTop = window.scrollY;
      element.scrollTop = 250;
      const heading = element.querySelector('h2')!;
      return { scrollTop: element.scrollTop, overflows: element.scrollHeight > element.clientHeight, pageStayed: window.scrollY === pageTop, headingOffset: heading.getBoundingClientRect().top - element.getBoundingClientRect().top };
    });
    expect(scroll.overflows).toBe(true);
    expect(scroll.scrollTop).toBe(250);
    expect(scroll.pageStayed).toBe(true);
    expect(Math.abs(scroll.headingOffset)).toBeLessThan(3);

  });
}
