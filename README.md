# EncycloMEdia

EncycloMEdia is the working title for a personal, responsive game catalogue.
The intended product combines manual game/playtime entry, personal reviews and
rankings, IGDB game discovery, and console-specific box/cartridge presentation.
Movies and books are possible later expansions.

## Current boundary

This repository is an initial scaffold: the official Vite React/TypeScript starter
and a minimal FastAPI application. It has no game endpoints, database schema,
IGDB integration, custom product interface, ranking logic, or deployment setup.
The starter counter is a framework demonstration, not a product feature.

The future hosting target is a desktop accessed from a phone over Tailscale.
Development commands below bind to loopback; remote phone access is not configured.

## Architecture

- `frontend/`: React/TypeScript browser UI, built by Vite; future styles/animations.
- `backend/`: Python/FastAPI HTTP application, served by Uvicorn; future IGDB,
  persistence, reviews, and rankings. Keep domain logic independent of HTTP routes.
- SQLite: approved initial persistence choice, not yet implemented. The future
  database stays on the backend desktop; browsers never open its file directly.

## Prerequisites and local tools

Verified tool versions: Node 24.23.0 LTS, npm 11.21.3, Python 3.13.17, uv 0.13.12.
The backend supports Python 3.13; direct dependencies and lockfiles pin the setup.
Node 25 installed elsewhere on this machine is not the project runtime.

Ignored portable tools are at `.tools/node/` and `.tools/uv/`. They are not included
in a Git checkout. To reproduce them, use the exact official downloads and
checksum-verified bootstrap commands in [verification](docs/verification.md).
Python is supplied by an existing installation; no global tools were installed.

Run PowerShell from the repository root. In each new terminal, select the local
tools and caches for that terminal process only:

```powershell
$projectRoot = (Get-Location).Path
$env:PATH = "$projectRoot\.tools\node;$projectRoot\.tools\uv;$env:PATH"
$env:npm_config_cache = "$projectRoot\.cache\npm"
$env:UV_CACHE_DIR = "$projectRoot\.cache\uv"
$env:UV_PYTHON_DOWNLOADS = 'never'
node --version
npm.cmd --version
uv.exe --version
python --version
```

This does not modify system PATH, shell profiles, or execution policy. No virtual
environment activation script is needed. Verify that `python` resolves to Python
3.13.17 before creating the backend environment.

## Install from the locks

From the repository root after selecting the tools above:

```powershell
npm.cmd --prefix frontend ci --ignore-scripts --no-audit --no-fund
uv.exe --directory backend sync --locked --no-build
```

Dependencies live in `frontend/node_modules/` and `backend/.venv/`. Both are ignored.
`frontend/package-lock.json` retains npm integrity hashes; `backend/uv.lock` retains
exact resolution and distribution hashes. Preserve both manifests and locks.
The current Windows installation does not require npm lifecycle scripts or Python
source builds. Review those requirements before changing platform or dependencies.

## Check and build

Run these from the repository root after selecting the local tools:

```powershell
npm.cmd --prefix frontend ls --all
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
uv.exe --directory backend lock --check --offline
uv.exe pip check --python backend/.venv/Scripts/python.exe
uv.exe --directory backend run --locked ruff check .
uv.exe --directory backend run --locked ruff format --check .
```

The build includes TypeScript checking and writes ignored `frontend/dist/` output.
There is no application test suite yet. These checks verify the scaffold, not
future game, database, IGDB, animation, or ranking behavior.

## Local development

From the repository root, use separate PowerShell terminals with the local-tool
selection above:

```powershell
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

```powershell
uv.exe --directory backend run --locked python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Frontend: `http://127.0.0.1:5174/`. Backend OpenAPI: `http://127.0.0.1:8001/openapi.json`.
The backend has no product routes; `/` returning 404 is expected. The two components
are not connected. Stop each owned development process with Ctrl+C when finished.
Do not expose development servers as the future Tailscale deployment.

## Configuration and next decisions

The scaffold requires no credentials or database configuration. `backend/.env.example`
documents future `IGDB_CLIENT_ID` and `IGDB_CLIENT_SECRET` placeholders; it is not
loaded by the current application. Future real values belong only in ignored
`backend/.env`. Never place credentials or app access tokens in frontend code,
`VITE_` variables, logs, commits, or browser responses.

TODOs for subsequent scoped work:

- Implement and verify backend-only IGDB authentication and game retrieval first.
- Define the played-console allowlist, platform mappings (including Switch 2), and
  original-console presentation rules for retro games.
- Define manual entries, playtime units, reviews, ranking criteria, and schema.
- Develop the responsive visual design and choose animation dependencies as needed.
- Plan deployment, persistent storage/backup, and Tailscale access on the target host.

## Durable context

- [Agent working rules](AGENTS.md)
- [Architecture and design pipeline](docs/design-pipeline.md)
- [Setup verification and sources](docs/verification.md)
- [Ordered prompt library](prompts/)
- [Create/refresh or resume a handoff](handoffs/create-handoff.md)
- [Current handoff](handoffs/current.md) (created after the setup commit decision)

Setup evidence and later documentation links are completed in workflow order.
