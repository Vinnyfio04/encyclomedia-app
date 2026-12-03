# EncycloMEdia

EncycloMEdia is the working title for a personal, responsive game catalogue.
The intended product combines manual game/playtime entry, personal reviews and
rankings, IGDB game discovery, and console-specific box/cartridge presentation.
Movies and books are possible later expansions.

## Current boundary

The backend provides IGDB discovery, persistent SQLite metadata/search caching,
lightweight suggestions, and a paginated personal library with minimal add-entry
support. The frontend remains the official Vite React/TypeScript starter. Custom
product UI, review criteria, rankings, editing/deleting library entries, and deployment
are future work. The frontend is not connected to the backend yet.
The starter counter is a framework demonstration, not a product feature.

The future hosting target is a desktop accessed from a phone over Tailscale.
Development commands below bind to loopback; remote phone access is not configured.

## Architecture

- `frontend/`: React/TypeScript browser UI, built by Vite; future styles/animations.
- `backend/`: FastAPI/Uvicorn endpoints, reusable HTTPX IGDB client, backend-only
  configuration, SQLite storage/cache policy, metadata/library models, and tests.
- SQLite: `backend/data/encyclomedia.db` by default, owned by the backend. Browsers
  use the API; they never open the database file directly. There is no catalogue
  download or import at application startup.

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
uv.exe --directory backend run --locked python -m unittest discover -s tests -v
```

The build includes TypeScript checking and writes ignored `frontend/dist/` output.
The deterministic backend suite uses mocked HTTP transports and fake credentials.
It covers API contracts, token reuse/renewal, rate/concurrency limits, missing images,
configuration precedence, input validation, provider errors, cache expiry/persistence,
offline library reads, pagination, duplicate handling, and personal-data preservation.
For a live smoke
check using your local credentials, run from root:

```powershell
uv.exe --directory backend run --locked python -m scripts.verify_igdb
```

That check exercises FastAPI routes against real Twitch/IGDB data, verifies Switch
and Switch 2 filters, a public cover image, suggestion cache hits after app restart,
and offline library pagination. It creates/removes its own disposable SQLite database
under `.scratch`; it does not add test records to your real library. It prints safe
statuses/public metadata, not credentials. Animation and ranking remain future work.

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
Interactive endpoint documentation: `http://127.0.0.1:8001/docs`.
Backend `/` returning 404 is expected. The two components are not connected.
Stop each owned development process with Ctrl+C when finished.
Do not expose development servers as the future Tailscale deployment.

## Backend endpoints

- `GET /health`: makes a small authenticated IGDB request. HTTP 200 returns
  `{"status":"ok","provider":"igdb","authenticated":true}`. Missing/invalid
  credentials, provider errors, or malformed provider responses return 503 with
  a safe error code/message. This is a dependency check, not just process liveness;
  every call uses provider quota and responses have `Cache-Control: no-store`.
- `GET /games?search=Zelda&platform_id=130&limit=20&offset=0`: search game names.
  `search` is required (1-200 characters after trimming). `platform_id` is an optional
  positive IGDB ID; use `/platforms` to discover it. A filtered game still includes
  all its supported platforms. No platform allowlist is imposed yet.
- `GET /games/{game_id}`: metadata for one positive IGDB game ID; 404 if not found.
- `GET /games/suggestions?search=Zelda&platform_id=130&limit=10`: lightweight dynamic
  search results containing IDs, names, slugs, platform IDs/names, and small cover
  URLs. Requires 2-200 characters after trimming; default limit 10, maximum 20.
  Screenshots/artwork/platform logos are deliberately left for full detail requests.
- `GET /platforms?search=Switch&limit=20&offset=0`: list platforms, optionally filtered
  by a case-insensitive substring. Switch and Switch 2 are separate records.

List responses contain `items`, `limit`, `offset`, and `has_more`. Limits are 1-50
and offsets 0-10000. Invalid inputs return 422. Game metadata includes `id`, `name`,
`slug`, `platforms`, `cover`, `artworks`, and `screenshots`. Platforms include their
IGDB IDs/names and optional slug, abbreviation, and logo. Images include HTTPS
display/thumbnail URLs, image IDs, and dimensions when supplied by IGDB. Missing
covers/logos are `null`; absent collections are empty arrays. Covers are IGDB game
art and are not guaranteed to be specific to a platform's physical packaging.

Provider failures use `detail.code` and `detail.message`, without raw provider bodies
or credentials: 503 for configuration/authentication/rate-limit failures, 504 for
upstream timeouts, and 502 for network/provider/metadata failures. Rate-limit responses
include `Retry-After`. `/health` maps dependency failures to 503 consistently.

The provider client reuses/renews app tokens, spaces IGDB requests by at least 0.26 seconds,
and allows at most eight open requests. It retries one 401 and at most one short
429 response, returns promptly for longer cooldowns, and applies provider cooldowns
to subsequent requests. Run one backend worker; multiple workers/replicas sharing
credentials would require coordinated rate limiting first.

## Persistent cache and personal library

The database is created on backend startup, without fetching the catalogue. The
default path is `backend/data/encyclomedia.db`; optional `DATABASE_PATH` values are
relative to `backend/`, or absolute inside this project. Ignored database/journal
files are private runtime data and are not committed. No new database service or
Python dependency is required.

SQLite schema version 1 separates `game_metadata`, `platforms`, `game_platforms`,
`search_cache`, and `library_entries`. Full detail data is retained separately from
lean suggestions, so a suggestion refresh cannot erase screenshots/artwork. Personal
playtime and the chosen played platform are separate from provider metadata.

- Search/platform pages are cached for **10 minutes**; empty searches for **60 seconds**.
  Keys distinguish query text, platform filter, response type, page size, and offset.
  Identical concurrent misses share one provider fetch in the running process.
- Game details are fresh for **7 days** and refreshed on the next detail request
  after expiry. There is no periodic background sync or complete local catalogue.
- A provider failure can return an expired nonempty search snapshot for up to 24 hours
  after expiry, or existing full game details, marked `X-Cache: STALE`. Expired empty
  results do not conceal provider failures. Old search rows are pruned on cache writes.
- Metadata endpoints return `X-Cache: MISS`, `HIT`, or `STALE`, plus `X-Cache-Age`
  in seconds. Browser responses use `Cache-Control: no-store`; this is backend caching.
  `/health` bypasses caching and always checks the provider.
- A cache contains only games already encountered. An uncached query still searches
  IGDB's full catalogue; absence from local metadata does not mean a game is unavailable.

New library endpoints:

- `POST /library`: save either an IGDB selection or a manual title. Returns 201 and
  a `Location` header for the new record. Existing metadata is reused; an unseen
  IGDB ID is looked up first. Manual entries need no credentials/network access.
- `GET /library?limit=20&offset=0`: returns `items`, `total`, `limit`, `offset`, and
  `has_more`, newest saved ID first. Optional `search` matches a name substring;
  `platform_id` filters the platform actually played. Reads use SQLite only.
- `GET /library/{entry_id}`: one saved record, or 404. This ID identifies the personal
  library entry; `game.id` inside the response is the IGDB ID, or null for manual games.

Example add-entry JSON bodies (posting these saves real entries to your local library):

```json
{"igdb_id":237895,"played_platform_id":130,"playtime_minutes":90}
```

```json
{"name":"A manually entered game","platform_name":"SNES","playtime_minutes":60}
```

Provide exactly one of `igdb_id` or `name`. Playtime is a nonnegative integer in
minutes and defaults to zero. For an IGDB game, a supplied played-platform ID must
be among its supported platforms. Manual entries can use a free-text `platform_name`
or a previously cached `played_platform_id`, exclusively. Played platform may remain
unspecified. The same IGDB game/played-platform combination cannot be added twice
(409), while separate played platforms are separate entries. Reviews/rankings and
update/delete routes are not implemented in this milestone.

The database uses short transactions, foreign keys, a five-second lock timeout,
and SQLite's default rollback journal. WAL was not enabled on the bundled SQLite
3.50.4 build. Schema versions beyond 1 and unrecognized existing databases are
rejected rather than rewritten. Preserve/back up your database before future schema
changes; use SQLite's backup API or stop the backend before copying the live file.
Storage failures return a safe 503 without SQL, personal values, or filesystem paths.

## Configuration and next decisions

Set `IGDB_CLIENT_ID` and `IGDB_CLIENT_SECRET` locally. Configuration precedence is
process environment, then `backend/.env`, then an existing project-root `.env` as a
backend-only fallback. Files are resolved relative to the code, not the shell's
working directory, and values are loaded on startup. Prefer ignored `backend/.env`
using `backend/.env.example`; restart the backend after changing file values.
Missing credentials allow startup, but uncached provider calls and `/health` return
503. No database configuration is required by default. Fresh cache hits and saved library reads work
without provider credentials; uncached discovery and `/health` still require them.
Never place credentials or app access tokens in frontend code,
`VITE_` variables, logs, commits, or browser responses.

TODOs for subsequent scoped work:

- Connect a separately scoped frontend workflow to the verified metadata endpoints.
- Define the played-console allowlist and original-console presentation rules for
  retro games. IGDB Switch/Switch 2 IDs were verified through live platform discovery.
- Define review criteria, ranking rules, and library editing/removal behavior.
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
