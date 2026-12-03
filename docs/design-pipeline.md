# Architecture and development pipeline

## Status and decisions

EncycloMEdia is a working title for a personal responsive game catalogue. The user
approved React/TypeScript/Vite, Python/FastAPI/Uvicorn, SQLite as the initial database
choice, project-local tooling, and the bounded setup/documentation plan on
2026-12-02. See the [product prompt](../prompts/02-product-vision.md) for the source
and the [verification record](verification.md) for official references and checks.

Implemented: the official React/TypeScript starter and a FastAPI IGDB metadata API.
They run independently; the frontend does not call the backend yet. The backend
supports credential-backed health, cached game search/detail/platform discovery,
lightweight suggestions, and a paginated SQLite personal library with add-entry support.
Reviews, rankings, library edit/delete operations, and deployment remain future work.

The browser UI belongs in `frontend/`. Python HTTP/provider handling, cache policy,
and persistence belong in `backend/`; future calculations/ranking remain independent
of routes. Python's built-in SQLite driver owns a versioned local database behind
the API. Metadata refreshes never overwrite personal library fields.

React and custom CSS leave room for the user's planned console-specific visuals;
Motion is a possible later animation dependency. No visual design has been approved
or implemented. The generator's demonstration counter is not product behavior.

The first hosting target is a desktop reached privately from a phone over Tailscale.
This is a recorded intention, not a working deployment. Setup servers bind to loopback.

## Actual file map

```text
/
|-- .gitignore                  generated/private artifact exclusions
|-- .node-version               project Node runtime pin
|-- AGENTS.md                   durable working rules and context pointers
|-- README.md                   orientation, tools, install/check/dev commands
|-- frontend/
|   |-- .gitignore              official starter exclusions
|   |-- README.md               frontend scope and root-command pointer
|   |-- package.json            exact direct dependencies and npm scripts
|   |-- package-lock.json       npm resolution and integrity hashes
|   |-- index.html              browser entry with EncycloMEdia title
|   |-- vite.config.ts          React plugin; no backend proxy/integration
|   |-- eslint.config.js        generated React/TypeScript lint rules
|   |-- tsconfig.json           TypeScript project references
|   |-- tsconfig.app.json       browser TypeScript configuration
|   |-- tsconfig.node.json      build-tool TypeScript configuration
|   |-- public/
|   |   |-- favicon.svg         starter icon
|   |   `-- icons.svg           starter symbol sheet
|   `-- src/
|       |-- main.tsx            React root and global CSS
|       |-- App.tsx             official starter and demonstration counter
|       |-- App.css             starter component styles
|       |-- index.css           starter global styles
|       `-- assets/
|           |-- hero.png        starter artwork
|           |-- react.svg       starter React logo
|           `-- vite.svg        starter Vite logo
|-- backend/
|   |-- .python-version         Python 3.13.17 pin
|   |-- .env.example            safe backend credential variable names
|   |-- pyproject.toml          dependencies, Python range, uv/Ruff settings
|   |-- uv.lock                 Python resolution and distribution hashes
|   |-- app/
|   |   |-- __init__.py         package marker
|   |   |-- main.py             HTTP client lifespan and safe error translation
|   |   |-- config.py           backend credentials; no environment mutation
|   |   |-- igdb_client.py      tokens, pacing/retries, queries, metadata normalization
|   |   |-- models.py           metadata, suggestion, and library contracts
|   |   |-- catalog.py          cache policy, miss coalescing, library coordination
|   |   |-- storage.py          versioned SQLite schema and bounded page queries
|   |   `-- routes.py           discovery, suggestions, and library endpoints
|   |-- tests/
|   |   |-- test_igdb.py        provider/endpoint/configuration regression tests
|   |   `-- test_storage.py     persistence, TTL, outage, and library tests
|   `-- scripts/
|       `-- verify_igdb.py      repeatable live route/provider/image smoke check
|-- docs/
|   |-- design-pipeline.md      this current architecture and review loop
|   `-- verification.md         initial setup evidence and limitations
|-- prompts/
|   |-- 01-project-setup.md     normalized setup workflow prompt
|   |-- 02-product-vision.md    normalized product direction/revisions
|   `-- 03-igdb-integration.md  normalized future integration requirements
`-- handoffs/
    |-- create-handoff.md       reusable create/refresh and resume prompts
    `-- current.md              current local snapshot and milestone evidence
```

The current handoff records dated milestone snapshots; verify its Git claims against
the latest repository state. Ignored local directories include `.tools/`, `.cache/`,
`.scratch/`, `frontend/node_modules/`, `frontend/dist/`,
and `backend/.venv/`; they are not repository source or substitutes for lockfiles.

## Actual runtime flow

```text
Frontend development (independent)
Browser on loopback
  -> Vite serves frontend/index.html and transforms frontend/src/main.tsx
  -> React mounts frontend/src/App.tsx
  -> starter CSS/assets render; counter updates local React state
  -> no backend or external API request

Backend development (independent of frontend)
GET /games, /games/suggestions, /games/{game_id}, or /platforms on loopback
  -> Uvicorn loads backend/app/main.py:app
  -> main.py lifespan owns one shared HTTPX client and IGDB client
  -> routes.py validates query/path arguments
  -> catalog.py checks persistent SQLite cache via storage.py on a worker thread
  -> HIT: return cached metadata/page
  -> MISS: igdb_client.py uses a reusable app token and paced IGDB request
  -> store public metadata/query result IDs; preserve personal fields
  -> normalize/validate metadata using models.py
  -> JSON response with X-Cache status; labeled stale fallback during provider errors

POST /library -> validate IGDB selection or manual title -> save personal entry
GET /library or /library/{entry_id} -> SQLite only -> bounded personal-library response

GET /health -> authenticated minimal IGDB request -> 200 or safe 503
GET /openapi.json and /docs -> framework endpoint schema and interactive documentation

GET / on backend -> framework 404 (no root route)
```

## Intended later flow (not implemented)

```text
Game-name search + selected platform
  -> frontend request to Python backend
  -> existing verified backend metadata endpoints
  -> metadata returned to future UI; credentials/tokens stay backend-only
  -> user selects/enters a game and records playtime using existing POST /library
  -> existing paginated library reads populate future catalogue UI
  -> future personal reviews and derived ranking
```

The frontend connection, reviews, and ranking remain planned; no completed UI
interaction is implied. Backend IGDB discovery and basic SQLite library persistence
by the [IGDB prompt](../prompts/03-igdb-integration.md) is implemented and live-verified.
See the [README endpoint contracts](../README.md#backend-endpoints) and the latest
[handoff evidence](../handoffs/current.md). The initial verification record remains historical.

Backend configuration reads process variables first, then `backend/.env`, with an
existing root `.env` as a backend-only fallback. Token data stays in memory; it is
not part of API responses. A single worker owns request pacing/concurrency controls;
coordinated limiting is needed before using multiple workers with shared credentials.
The SQLite database remains local to the backend host and uses the default rollback
journal, not WAL. Five tables separate provider metadata/platform relationships,
short-lived search snapshots, and personal entries. Detail freshness is seven days;
search freshness is ten minutes (one minute for empty results). Full catalogue
mirroring, browser preload, and periodic background synchronization are not implemented.
Game covers are provider game artwork, not guaranteed console-specific packaging.

Manual game/playtime entry supersedes the earlier Nintendo playtime-import idea.
IGDB is for discovery/metadata, not personal playtime. The console allowlist,
retro/original-console presentation rules, personal criteria, ranking formula, and
library editing/removal semantics remain to be defined. Movies/books are optional future scope.

## Development review loop

```text
describe -> predict blast radius -> plan -> implement
  -> inspect Git diff -> verify behavior -> correct or commit
```

Read the current implementation and context first. Predict the exact affected files
and distinguish intended behavior from observed behavior. Keep changes within the
approved scope, inspect diff/untracked/staged files, and run meaningful checks from
the [README](../README.md) plus feature-specific verification as it becomes necessary.
Correct failures and rerun affected checks. A green scaffold build is not a game or
IGDB test. Commits require their applicable approval; the setup commit has a separate
review gate. Do not fetch, push, publish, or deploy as part of the setup workflow.

Update relevant context only within the authorized file scope. Preserve historical
verification; create/refresh the [handoff](../handoffs/create-handoff.md) when requested
or when an authorized milestone requires it. Archived prompts do not grant new authority.
