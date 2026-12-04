# GestaltNotes development

## Start and stop

- Run commands from the **GestaltNotes** repository root, not the parent workspace or GestaltQuestions.
- Check that `backend/.env.docker` and `frontend/.env.dev.docker` exist and contain only development/emulator configuration. Keep those files and credentials out of Git. If they are missing, stop rather than copying production settings.
- Start with `docker compose up -d`. Reuse existing images for routine restarts and bind-mounted source changes. Use `docker compose up -d --build` when a Dockerfile, build input, or image-installed dependency changes, or when an image needs to be rebuilt. Do not force a rebuild on every start.
- Check `docker compose ps` and, if needed, `docker compose logs --tail=100`. The frontend is normally at `http://localhost:5173`, the API docs at `http://localhost:8000/docs`, and the Firebase Emulator UI at `http://localhost:4000`. If the cloud task reserves port 8000, use an available host port and update the frontend's API base URL to match.
- Use `docker compose stop` when pausing work. Do not delete volumes as part of routine shutdown.

## Emulator-only account smoke test

- Never contact production Firebase for development or cloud tests. Before any signup, sign-in, or upload, verify that the frontend is running in development mode with Auth on port 9099 and Storage on 9199, and that the backend is explicitly configured to use the Compose Firebase emulators. Verify both emulators are responding. If either emulator is missing or any target is unclear, stop. Do not fall back to production.
- Use a new disposable student account with a unique `playtest-…@example.test` address and a generated password. Never print or commit the password or an auth token.
- **Terminal:** Use the local API's documented `POST /users/` request to create the test user. Confirm success in the local API and Auth emulator, not a production console.
- **Browser:** Use local Swagger at `/docs` and its **Try it out** action for the same endpoint with a different disposable test user. Then use the actual GestaltNotes sign-in page to verify that a test user can reach the student UI. Account creation and browser sign-in are distinct checks.
- Report which paths actually worked. If a service is unavailable, report the blocker rather than treating an emulator or API response as proof the whole UI flow works.
