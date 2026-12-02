# Working rules

- Project name: **EncycloMEdia**, a working title. Package identifiers use
  `encyclomedia`. Keep changes inside this repository and inspect files before edits.
- Read `README.md`, `docs/design-pipeline.md`, relevant verification evidence,
  `prompts/`, and `handoffs/current.md` before dependent work. Missing files during
  initial setup are gaps, not permission to invent completed behavior.
- `frontend/` owns React/TypeScript UI; `backend/` owns Python HTTP handling,
  future IGDB communication and persistence. Keep domain logic separate from routes.
  SQLite is planned; no schema or component integration exists at setup time.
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
- Keep secrets and personal database files ignored. Never print, commit, or send
  credentials. Future IGDB uses backend `.env` only, HTTPX, and a separate
  `igdb_client.py`; no unofficial Nintendo APIs. The current scaffold needs no secrets.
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
