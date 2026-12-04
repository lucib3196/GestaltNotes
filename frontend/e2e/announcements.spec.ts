import { expect, test } from "@playwright/test";

test.use({ serviceWorkers: "block" });

test("admin saves a category, inline image, and labeled link in an announcement draft", async ({ page, context }) => {
  const email = process.env.PLAYTEST_ADMIN_EMAIL;
  const password = process.env.PLAYTEST_ADMIN_PASSWORD;
  test.skip(
    process.env.PLAYTEST_ANNOUNCEMENTS_EMULATOR_ONLY !== "1" || !email || !password,
    "Requires an explicitly verified emulator-only API/Storage setup and a local admin account.",
  );

  // Host-level allowlist keeps this browser check from contacting any real Firebase service.
  await context.route("**/*", (route) => {
    const { hostname } = new URL(route.request().url());
    return ["localhost", "127.0.0.1", "[::1]"].includes(hostname)
      ? route.continue()
      : route.abort("blockedbyclient");
  });

  await page.goto("/login");
  await expect(page.getByText(/Running in emulator mode/)).toBeVisible();
  await page.getByLabel("Email", { exact: true }).fill(email!);
  await page.getByLabel("Password", { exact: true }).fill(password!);
  await page.locator("form").getByRole("button", { name: "Log In", exact: true }).click();
  await expect(page.getByRole("link", { name: "Admin", exact: true })).toBeVisible();
  await page.goto("/admin/announcements");

  const title = `PLAYTEST rich announcement ${Date.now()}`;
  await page.getByRole("button", { name: "Create announcement", exact: true }).click();
  const editor = page.getByRole("dialog");
  await editor.getByRole("textbox", { name: /^Title/ }).fill(title);
  await editor.getByRole("textbox", { name: "App version" }).fill("0.0.1");
  await editor.getByRole("combobox", { name: "Category" }).selectOption("feature");
  await editor.getByRole("textbox", { name: "Message" }).fill("## Changes\n\nNow with images.");
  await editor.getByRole("button", { name: "Save draft", exact: true }).click();
  const details = page.getByRole("complementary", { name: "Announcement details" });
  await expect(details.getByRole("heading", { name: title })).toBeVisible();

  try {
    await details.getByRole("button", { name: "Edit draft" }).click();
    await expect(editor.getByRole("combobox", { name: "Category" })).toHaveValue("feature");
    await editor.getByLabel("Add announcement image").setInputFiles({
      name: "screen.png",
      mimeType: "image/png",
      buffer: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aD1sAAAAASUVORK5CYII=", "base64"),
    });
    await expect(editor.getByRole("img", { name: "screen" })).toBeVisible();
    await editor.getByRole("button", { name: "Add link" }).click();
    await editor.getByLabel("Link label").fill("Watch the demo");
    await editor.getByLabel("Website or video URL").fill("https://youtu.be/example");
    await editor.getByRole("button", { name: "Insert link" }).click();
    await expect(editor.getByRole("link", { name: "Watch the demo" })).toHaveAttribute("href", "https://youtu.be/example");
    await editor.getByRole("button", { name: "Save changes", exact: true }).click();
    await expect(editor).not.toBeVisible();
    await expect(details.getByText("New feature", { exact: true })).toBeVisible();
    await expect(details.getByRole("img", { name: "screen" })).toHaveAttribute("src", /^blob:/);
    await expect(details.getByRole("link", { name: "Watch the demo" })).toHaveAttribute("target", "_blank");
  } finally {
    if (await editor.isVisible()) {
      page.once("dialog", (dialog) => dialog.accept());
      await editor.getByRole("button", { name: "Cancel", exact: true }).click();
    }
    await details.getByRole("button", { name: "Delete announcement" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Delete announcement", exact: true }).click();
    await expect(page.getByRole("button").filter({ hasText: title })).toHaveCount(0);
  }
});
