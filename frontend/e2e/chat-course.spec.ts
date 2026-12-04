import { expect, test } from '@playwright/test';

async function login(page: import('@playwright/test').Page) {
  const email = process.env.PLAYTEST_STUDENT_EMAIL;
  const password = process.env.PLAYTEST_STUDENT_PASSWORD;
  if (!email || !password) throw new Error('Missing local student test credentials');
  await page.goto('/login');
  await page.getByLabel('Email', { exact: true }).fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.locator('form').getByRole('button', { name: 'Log In', exact: true }).click();
  await expect(page.getByRole('link', { name: 'Feedback', exact: true })).toBeVisible();
  await page.goto('/chat');
}
const courses = ['Mechanics', 'Thermodynamics'].map((name, index) => ({
  course: { id: `course-${index}`, name },
  vectorstore: { status: 'ready', collection_name: `notes-${index}`, embedding_model: 'test-embedding' },
}));

test('first enrolled course is selected and manual choices are preserved', async ({ page }) => {
  await page.route('**/courses/me/chat-context', route => route.fulfill({ json: courses }));
  await login(page);
  const picker = page.getByRole('combobox', { name: 'Chat course', exact: true });
  await expect(picker).toHaveValue('course-0');
  await picker.selectOption('course-1');
  await expect(picker).toHaveValue('course-1');
  await picker.selectOption('default');
  await expect(picker).toHaveValue('default');
  await expect(picker.locator('option:checked')).toHaveText('General assistant — no course');
  // Trigger an unrelated state change to ensure auto-selection does not override the user.
  await page.getByRole('combobox', { name: 'Chat model', exact: true }).selectOption('gemini-2.5-flash');
  await expect(picker).toHaveValue('default');
});

test('no enrollments keeps the descriptive general assistant option', async ({ page }) => {
  await page.route('**/courses/me/chat-context', route => route.fulfill({ json: [] }));
  await login(page);
  const picker = page.getByRole('combobox', { name: 'Chat course', exact: true });
  await expect(picker.locator('option:checked')).toHaveText('General assistant — no course');
});

test('unavailable course notes are skipped for the first ready enrollment', async ({ page }) => {
  await page.route('**/courses/me/chat-context', route => route.fulfill({ json: [{ ...courses[0], vectorstore: null }, courses[1]] }));
  await login(page);
  const picker = page.getByRole('combobox', { name: 'Chat course', exact: true });
  await expect(picker).toHaveValue('course-1');
  await expect(picker.locator('option[value="course-0"]')).toBeDisabled();
});
