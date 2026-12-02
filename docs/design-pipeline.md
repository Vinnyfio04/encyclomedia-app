# Architecture and development pipeline

## Status and decisions

EncycloMEdia is a working title for a personal responsive game catalogue. The user
approved React/TypeScript/Vite, Python/FastAPI/Uvicorn, SQLite as the initial database
choice, project-local tooling, and the bounded setup/documentation plan on
2026-12-02. See the [product prompt](../prompts/02-product-vision.md) for the source
and the [verification record](verification.md) for official references and checks.

Implemented: the official React/TypeScript starter and a minimal FastAPI instance.
They run independently. There are no frontend API calls, game endpoints, domain
functions, database files/schemas, IGDB requests, or deployment integrations.

The browser UI belongs in `frontend/`. Python HTTP handling and future IGDB and
persistence belong in `backend/`; future calculations/ranking should be independent
of routes. SQLite will live on the server desktop behind the Python application.
No database library or schema has been selected/implemented beyond that engine choice.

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
|   |-- .env.example            empty future IGDB variable names; not loaded
|   |-- pyproject.toml          dependencies, Python range, uv/Ruff settings
|   |-- uv.lock                 Python resolution and distribution hashes
|   `-- app/
|       |-- __init__.py         package marker
|       `-- main.py             minimal FastAPI application instance
|-- docs/
|   |-- design-pipeline.md      this current architecture and review loop
|   `-- verification.md         initial setup evidence and limitations
|-- prompts/
|   |-- 01-project-setup.md     normalized setup workflow prompt
|   |-- 02-product-vision.md    normalized product direction/revisions
|   `-- 03-igdb-integration.md  normalized future integration requirements
`-- handoffs/
    `-- create-handoff.md       reusable create/refresh and resume prompts
```

`handoffs/current.md` is separately scheduled for Stage 7, after the setup commit
decision. It is not represented above as already created. Ignored local directories
include `.tools/`, `.cache/`, `.scratch/`, `frontend/node_modules/`, `frontend/dist/`,
and `backend/.venv/`; they are not repository source or substitutes for lockfiles.

## Actual runtime flow

```text
Frontend development (independent)
Browser on loopback
  -> Vite serves frontend/index.html and transforms frontend/src/main.tsx
  -> React mounts frontend/src/App.tsx
  -> starter CSS/assets render; counter updates local React state
  -> no backend or external API request

Backend development (independent)
GET /openapi.json on loopback
  -> Uvicorn loads backend/app/main.py:app
  -> FastAPI generates its framework OpenAPI document
  -> JSON contains the application title and an empty product-route map
  -> response to caller

GET / on backend -> framework 404 (no root route)
```

## Intended later flow (not implemented)

```text
Game-name search + selected platform
  -> frontend request to Python backend
  -> backend-only IGDB client using HTTPX and app access token
  -> IGDB metadata response
  -> validated metadata returned to UI; credentials/tokens stay backend-only
  -> user selects/enters a game and records personal data
  -> future backend persistence in SQLite
  -> future catalogue display, personal reviews, and derived ranking
```

No filenames, routes, schema, ranking formula, or completed interactions are implied
by that planned flow. The future client file `backend/app/igdb_client.py` is explicitly
required by the [IGDB prompt](../prompts/03-igdb-integration.md), but does not exist yet.
Authentication and game retrieval must be verified before further integration.

Manual game/playtime entry supersedes the earlier Nintendo playtime-import idea.
IGDB is for discovery/metadata, not personal playtime. The console allowlist,
retro/original-console rules, personal criteria, ranking formula, and fallback/manual
game semantics remain to be defined. Movies/books are optional future scope.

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
