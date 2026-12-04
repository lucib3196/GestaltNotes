---
name: gestalt-ui-test
description: Explore and test the GestaltNotes UI using Playwright MCP, investigate browser failures, and propose or maintain Playwright regression tests using local student, educator, and admin accounts.
---

# GestaltNotes UI testing

## Environment

- Work from the GestaltNotes repository.
- App URL: http://localhost:5173
- Backend API documentation: http://localhost:8000/docs
- Firebase Emulator UI: http://localhost:4000
- Use the local backend and Firebase emulators.
- Consult the repository README for startup commands.
- If browser tools or required services are unavailable,
  report the failed step and error. Do not claim testing succeeded.

## Accounts

Read credentials from frontend/.env.playtest.local,
relative to the repository root:

| Role | Email variable | Password variable |
|------|----------------|-------------------|
| Student | PLAYTEST_STUDENT_EMAIL | PLAYTEST_STUDENT_PASSWORD |
| Educator | PLAYTEST_EDUCATOR_EMAIL | PLAYTEST_EDUCATOR_PASSWORD |
| Admin | PLAYTEST_ADMIN_EMAIL | PLAYTEST_ADMIN_PASSWORD |

- Use the role appropriate to the requested workflow.
- Use admin only for admin functionality or permission checks.
- Accounts must already exist with matching backend roles.
  Credential variables do not create users or grant permissions.
- If credentials are missing or login fails, report the issue.
  Do not reset passwords or change roles automatically.
- Read credentials without printing their values.
- Never include passwords, tokens, or authentication state
  in committed files, screenshots, or reports.
- Confirm the active account when switching roles.
- Keep authentication state separate for each role.

## Explore and verify

1. Establish the requested scope and expected behavior from
   the user request and existing application requirements.
2. Open the app with Playwright MCP and inspect its current state.
3. Sign in through the UI when the workflow requires authentication.
4. Exercise the requested flow and relevant validation or failure cases.
5. Verify visible outcomes. For saved data, reload and check persistence.
6. Investigate relevant console errors and failed network requests.

Use page snapshots to locate controls. Use screenshots when
assessing layout, clipping, spacing, or responsive behavior.

For permission checks, verify restricted routes and operations;
a hidden navigation link alone does not prove access is denied.

Create disposable content prefixed with PLAYTEST. Modify or
delete only test data created for the task or explicitly designated
as disposable. Do not alter unrelated users or shared settings.

## Propose changes and write tests

Before editing application code, test files, or configuration,
show the proposed changes and wait for user acceptance.

For regression tests:
- Follow the repository's existing Playwright configuration.
- Use observed UI labels and accessible roles for locators.
- Assert meaningful outcomes rather than successful clicks.
- Use condition-based waits instead of arbitrary sleeps.
- Keep test data independent and clean up created records.
- Keep login tests unauthenticated at their starting point.
- When reusing Firebase authentication state, include IndexedDB
  and keep saved state out of Git.

Run relevant tests after approved changes, and repeat the browser
steps that originally exposed the issue.

Distinguish application defects, test defects, and environment failures.
Do not weaken assertions or skip failing tests just to obtain a pass.

## Report

Include:
- Flows and roles actually tested.
- Findings with expected behavior, actual behavior,
  and reproduction steps.
- Relevant console or network evidence.
- Test results and any remaining unverified behavior.

Separate subjective usability observations from confirmed failures.
