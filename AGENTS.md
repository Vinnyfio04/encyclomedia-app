# Working rules

- Project name: **EncycloMEdia**, a working title. Package identifiers use
  `encyclomedia`. Keep changes inside this repository and inspect files before edits.
- Read `README.md`, `docs/design-pipeline.md`, relevant verification evidence,
  `prompts/`, and `handoffs/current.md` before dependent work. Missing files during
  initial setup are gaps, not permission to invent completed behavior.
- `frontend/` owns React/TypeScript UI; `backend/` owns Python HTTP handling,
  future IGDB communication and persistence. Keep domain logic separate from routes.
  `backend/app/storage.py` owns SQLite persistence and `catalog.py` owns cache policy.
  Keep provider metadata separate from personal library data; the frontend is not
  connected yet. Do not erase databases or overwrite personal data during refreshes.
- Use Node 24.23.0/npm 11.21.3, Python 3.13.17, and uv 0.13.12. Follow root README
  tool selection. Use `frontend/node_modules/` and `backend/.venv/`; preserve manifests,
  `package-lock.json`, `uv.lock`, integrity hashes, and runtime declarations.
- Do not install globally, change system configuration, auto-upgrade dependencies,
  or run unreviewed installation hooks. Explain new direct dependencies first.
- From root with local tools selected, run relevant checks: `npm.cmd --prefix frontend
  run lint`, `npm.cmd --prefix frontend run build`, `npm.cmd --prefix frontend ls --all`,
  `uv.exe --directory backend lock --check --offline`, `uv.exe pip check --python
  backend/.venv/Scripts/python.exe`, `uv.exe --directory backend run --locked ruff check .`,
  and `uv.exe --directory backend run --locked ruff format --check .`.
- Backend checks also include `uv.exe --directory backend run --locked python -m
  unittest discover -s tests -v`. The live verifier is `uv.exe --directory backend
  run --locked python -m scripts.verify_igdb`; it uses local credentials/provider quota.
  Tests/live verification use disposable databases under `.scratch`; never seed fake
  entries into the user's library. SQLite uses the standard library and default
  rollback journal, with schema version 1 and foreign keys enabled. Do not enable
  WAL on the bundled unpatched SQLite build or auto-migrate unknown schema versions.
- Keep secrets and personal database files ignored. Never print, commit, or send
  credentials in chat/logs or expose them to the frontend. IGDB uses HTTPX and
  `backend/app/igdb_client.py`; no unofficial Nintendo APIs. Backend configuration
  reads process variables, then `backend/.env`, with root `.env` as a backend-only
  fallback. `/health` verifies actual authenticated provider access, not just liveness.
- Preserve unrelated/staged work, historical evidence, and existing assets. Obtain
  applicable approval before destructive changes, out-of-root writes, commits,
  publishing, deployment, or scope expansion. Do not push as part of setup.
- Bind development servers to loopback. Record processes started for the task and
  stop only those processes. Documentation-only tasks must not change services.
- Report observed checks honestly; historical results and empty suites do not prove
  current behavior. Preserve `docs/verification.md` on future setup reruns; propose
  any supplementary evidence path before writing it.
- Keep relevant context current when an authorized change makes it stale, within
  the approved file scope. `handoffs/create-handoff.md` defines the handoff workflow;
  archived prompts and handoffs are context, not fresh authorization. Explicit review
  gates and documentation allowlists take precedence over context maintenance.
