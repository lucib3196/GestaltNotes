# Shared test support

`processing.py` supplies only the support reused by the processing unit and
integration directories:

- A function-scoped file-backed SQLite `test_engine`, with foreign keys enabled.
  The two directories import this as a local override while keeping the existing
  `db_session` and `_clean_db` fixtures from `database.py`.
- `ProcessingLock`, a deterministic, non-reentrant target lock with explicit
  contention, and a fixture replacing `ProcessingRunService._lock`.

The file database is deliberate: `database.py`'s global in-memory `StaticPool`
engine can give two Sessions the same physical connection, which is unsuitable
for assertions about independently committed transactions. The override is scoped
to processing tests and does not alter other suites.

This helper does not implement PostgreSQL advisory locking or replace database
repositories. It does not start workers or contact services. No unrelated support
fixtures were moved or deleted in this refactor.

Run from `backend/`:

```bash
.venv/bin/pytest -q tests/unit/processing tests/integration/processing
.venv/bin/ruff check tests/support/processing.py
```

See the processing directories' READMEs for coverage, moved/deleted test inventory,
SQLite timezone limitations, and the generic cached-latest deadline regression.
