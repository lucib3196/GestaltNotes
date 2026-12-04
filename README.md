# GestaltNotes

## Prerequisites

- Python 3.12+
- Poetry
- Node.js
- Firebase CLI (`npm install -g firebase-tools`)
- Java 11+ (required for Firebase emulators)

## Environment Setup

Needs a .env file for both frontend and backend folders

## Running Locally

Open three terminal windows:

**Terminal 1 — Backend API**

```bash
cd backend
poetry install
poetry run python src/main.py
```

**Terminal 2 — Firebase Emulators**

```bash
cd frontend
firebase emulators:start --project gestaltnotes
```

**Terminal 3 — Frontend**

```bash
cd frontend
npm install
npm run dev
```

The app will be available at `http://localhost:5173`.  
The API docs (Swagger) will be available at `http://localhost:8000/docs`.  
The Firebase Emulator UI will be available at `http://localhost:4000`.

## Creating Test Users

With the backend and emulators running, use the Swagger UI at `http://localhost:8000/docs` to create test accounts.

**Create a student:**

```json
POST /users/
{
  "first_name": "Test",
  "last_name": "Student",
  "email": "student@test.com",
  "password": "password123",
  "role": "student"
}
```

**Create an educator:**

```json
POST /users/
{
  "first_name": "Test",
  "last_name": "Professor",
  "email": "professor@test.com",
  "password": "password123",
  "role": "educator"
}
```

## Announcements with images and links

In **Admin → Announcements**, create a draft and select a category. Existing
announcements default to **General update**. Reopen the draft to add images
(PNG, JPEG, or WebP; up to five images and 5 MB each). Use **Add link** to insert
a labeled web or video URL; videos open as links rather than embedding a player.
Save and review the preview before publishing.

Images are stored separately from Markdown and served through the announcement
API. Draft images are available to the author; published images are also
available to assigned recipients. The generic file endpoint does not serve
announcement images.

Before rolling out this feature to a Firebase-backed environment, apply the
database migration and deploy the updated `storage.rules` (or equivalent rules
that block direct Firebase client access to `announcements/`). Verify the full
publish-to-recipient flow with the Firebase emulators and disposable accounts
before release. No production credentials are needed for the local test.
