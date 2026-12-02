# Initial setup verification

Run date: **2026-12-02**, America/New_York. This file was newly created during the
approved full setup. Results describe this scaffold at that date, not future
product behavior. Preserve this record on later setup reruns.

## Scope and environment

The selected repository root was an empty, ordinary Windows directory with no
applicable ancestor `AGENTS.md`, existing documentation, dependency environment,
or enclosing Git repository. Read-only Git inspection reported no repository;
branch, HEAD, index, remotes, and history were therefore not applicable initially.
No pre-existing work or protected documentation/assets were present.

Windows reported build 26200; PowerShell was 7.6.9. Git 2.51.0.windows.1 resolved
through `C:/Program Files/Git/cmd/git.exe`. Existing Python 3.13.17 was reused.
Its bundled SQLite reported 3.50.4; no database was created.

After process-local PATH selection as documented in the root README:

```powershell
Get-Command node,npm.cmd,uv.exe,python
node --version
npm.cmd --version
uv.exe --version
python --version
```

Observed: Node 24.23.0 and npm 11.21.3 from `.tools/node/`; uv 0.13.12 from
`.tools/uv/`; Python 3.13.17 from the existing Python installation. The installed
system Node 25.7.0 was not used for generation, installation, checks, or builds.
No system PATH, shell profile, execution policy, or global package was changed.

## Official sources consulted

Consulted 2026-12-02:

- [Node release support](https://nodejs.org/en/about/previous-releases): Node 24
  is LTS; Node 25 is EOL.
- [Vite guide](https://vite.dev/guide/) and [React Vite setup](https://react.dev/learn/build-a-react-app-from-scratch).
- [FastAPI version guidance](https://fastapi.tiangolo.com/deployment/versions/),
  [FastAPI package metadata](https://pypi.org/project/fastapi/), and
  [Uvicorn package metadata](https://pypi.org/project/uvicorn/): selected releases
  require Python >=3.11; Python 3.13 meets that requirement.
- [Python support](https://www.python.org/downloads/): Python 3.13 remains supported.
- [uv installation](https://docs.astral.sh/uv/getting-started/installation/) and
  [project environments/locks](https://docs.astral.sh/uv/concepts/projects/layout/).
- [SQLite use cases](https://www.sqlite.org/whentouse.html): informs the approved
  single-host personal-app database choice; this is a design decision, not a DB test.
- [Motion](https://motion.dev/docs/react): future animation option, not installed.
- [IGDB](https://api-docs.igdb.com/), [Twitch client credentials](https://dev.twitch.tv/docs/authentication/getting-tokens-oauth/#client-credentials-grant-flow),
  and [HTTPX](https://www.python-httpx.org/): future integration requirements only.

## Portable tool bootstrap

Exact selected distributions:

- Node archive: `https://nodejs.org/dist/v24.23.0/node-v24.23.0-win-x64.zip`
- Node checksums: `https://nodejs.org/dist/v24.23.0/SHASUMS256.txt`
- Node archive SHA-256: `7f8cb5585b380e593928948c25f94dedea987f5f5a8d51fbbf3b2a1511cc8772`
- uv metadata: `https://pypi.org/pypi/uv/0.13.12/json`
- uv wheel: `uv-0.13.12-py3-none-win_amd64.whl`
- uv wheel SHA-256: `6122dd1196dc2fcd236c4d13a327eeae995ec62bf3b85428c8aef7c72ccf0808`

Both SHA-256 checks matched the official published metadata before extraction.
The tools were extracted to `.tools/node/` and `.tools/uv/`; no downloaded shell
installer was executed. These ignored directories are not part of the commit.

For a fresh Windows x64 checkout without those directories, the following is the
normalized equivalent of the successful bootstrap operations. Run from root with
network access and existing PowerShell 7/Python 3.13.17. Stop on a checksum mismatch;
do not overwrite an existing tool installation to make this succeed.

```powershell
$ErrorActionPreference = 'Stop'
$projectRoot = (Get-Location).Path
if ((Test-Path '.tools/node') -or (Test-Path '.tools/uv')) {
    throw 'Inspect existing tools before bootstrap'
}
New-Item -ItemType Directory -Path '.tools/downloads' -Force | Out-Null
$nodeBase = 'https://nodejs.org/dist/v24.23.0'
$nodeName = 'node-v24.23.0-win-x64.zip'
Invoke-WebRequest "$nodeBase/$nodeName" -OutFile ".tools/downloads/$nodeName"
Invoke-WebRequest "$nodeBase/SHASUMS256.txt" -OutFile '.tools/downloads/node-SHASUMS256.txt'
$published = Get-Content '.tools/downloads/node-SHASUMS256.txt' |
    Where-Object { $_ -match ('\s' + [regex]::Escape($nodeName) + '$') }
if (@($published).Count -ne 1) { throw 'Expected one published Node checksum' }
$actual = (Get-FileHash ".tools/downloads/$nodeName" -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne ($published -split '\s+')[0] -or
    $actual -ne '7f8cb5585b380e593928948c25f94dedea987f5f5a8d51fbbf3b2a1511cc8772') {
    throw 'Node checksum mismatch'
}
Expand-Archive ".tools/downloads/$nodeName" '.tools/downloads/node-extracted'
Move-Item -LiteralPath '.tools/downloads/node-extracted/node-v24.23.0-win-x64' -Destination '.tools/node'
$metadata = Invoke-RestMethod 'https://pypi.org/pypi/uv/0.13.12/json'
$wheel = @($metadata.urls | Where-Object { $_.filename -eq 'uv-0.13.12-py3-none-win_amd64.whl' })
if ($wheel.Count -ne 1) { throw 'Expected one uv wheel' }
$wheelPath = Join-Path $projectRoot ".tools/downloads/$($wheel[0].filename)"
Invoke-WebRequest $wheel[0].url -OutFile $wheelPath
$actual = (Get-FileHash $wheelPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $wheel[0].digests.sha256 -or
    $actual -ne '6122dd1196dc2fcd236c4d13a327eeae995ec62bf3b85428c8aef7c72ccf0808') {
    throw 'uv checksum mismatch'
}
$archive = [IO.Compression.ZipFile]::OpenRead($wheelPath)
try {
    $entry = @($archive.Entries | Where-Object { $_.FullName -match '(^|/)uv\.exe$' })
    if ($entry.Count -ne 1) { throw 'Expected one uv executable' }
    New-Item -ItemType Directory -Path '.tools/uv' -Force | Out-Null
    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry[0], (Join-Path $projectRoot '.tools/uv/uv.exe'))
} finally { $archive.Dispose() }
```

The bootstrap itself was not retested in a second fresh directory. Actual fresh
dependency installs are documented below. Other operating systems need equivalent
official binaries; those paths and procedures have not been tested.

## Generator and dependency preparation

Generator: **create-vite 9.4.0**, official npm tarball, checked against registry
integrity before execution:

```text
sha512-dfvIzRndYnd7iyMU6HJEZcDPrdtmJpSy9RgOT3PN+3bUg+OnbSoCP/4V4eIURZ7zXCrUQKJ43kUULkUMKyQ99Q==
```

Its package metadata, engine requirement (`^20.19.0 || >=22.12.0`), help, relevant
generation/install branches, and starter scripts were inspected first. Node 24.23.0
satisfies its engine requirement. Exact generator commands from root:

```powershell
.\.tools\node\node.exe .\.tools\create-vite\package\index.js --help
.\.tools\node\node.exe .\.tools\create-vite\package\index.js frontend --template react-ts --eslint --no-devtools --no-interactive --no-immediate
```

Generation passed without installing dependencies, starting a service, or
overwriting a pre-existing directory. The generator's ESLint option was selected
instead of its default Oxlint. Product UI and optional compiler/devtools were not added.
The package name became `encyclomedia-frontend`; its HTML title became EncycloMEdia.
Direct generated dependency ranges were pinned to their template versions.

Frontend direct runtime dependencies: React/React DOM 19.3.1. Development dependencies:
Vite 8.4.0, React plugin 6.3.0, TypeScript 6.0.3, ESLint and its generated React/TS
configuration packages, and generated type packages. Exact versions are canonical
in `frontend/package.json`; the full graph is in `frontend/package-lock.json`.
The generator's Node type definitions are development-only and do not change the
selected Node 24 runtime.

Backend direct runtime dependencies: FastAPI 0.165.0 and Uvicorn 0.55.0; Ruff 0.17.6
is a development dependency. Package metadata was read before installation. uv
locked 16 entries (including the virtual local project) and installed 15 packages.
Every third-party locked backend package offered a wheel; source builds were disabled.

Initial lock/install commands, root working directory, with README tool selection:

```powershell
npm.cmd install --prefix frontend --package-lock-only --ignore-scripts --no-audit --no-fund --fetch-retries=0 --fetch-timeout=20000 --registry https://registry.npmjs.org
npm.cmd ci --prefix frontend --ignore-scripts --no-audit --no-fund --fetch-retries=0 --fetch-timeout=20000
uv.exe lock --project backend --python <verified-existing-python-3.13.17-executable> --default-index https://pypi.org/simple
uv.exe sync --project backend --locked --no-build --python <verified-existing-python-3.13.17-executable>
```

The Python placeholder above redacts an unnecessary user-specific interpreter path;
it was passed as a quoted absolute executable path in the actual commands. It is
not a literal copyable argument. Routine reproduction uses README commands instead.

Observed: npm installed 162 packages. Its lockfile has 189 entries including
platform-specific optional packages; all third-party entries have integrity hashes.
Only macOS-only `fsevents` declares an install lifecycle script in the lock, and it
was not installed on Windows. Installed package manifests were also inspected;
their prepare declarations were not run. No lifecycle scripts were enabled.

## Checks run and results

All commands below ran from root, with the local tools/cache selection in README,
unless a different working directory is explicitly stated. No auto-fix flags were used.

```powershell
npm.cmd --prefix frontend ls --all
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
uv.exe --directory backend lock --check --offline
uv.exe pip check --python backend/.venv/Scripts/python.exe
uv.exe --directory backend run --locked ruff check .
uv.exe --directory backend run --locked ruff format --check .
uv.exe --directory backend run --locked python -c "import sys, json; from app.main import app; schema=app.openapi(); assert schema['info']['title'] == 'EncycloMEdia'; assert schema['paths'] == {}; assert sys.prefix != sys.base_prefix; print(json.dumps({'title': schema['info']['title'], 'paths': schema['paths'], 'python': sys.version.split()[0], 'isolated': True}))"
```

Observed results:

- npm dependency tree: passed; no invalid or missing dependencies.
- ESLint: exit 0, no diagnostics.
- TypeScript + Vite production build: passed, 20 modules transformed. Output in
  ignored `frontend/dist/`; JS bundle approximately 221.92 kB / 69.16 kB gzip.
- uv lock: current, 16 entries resolved.
- Backend consistency: all 15 installed packages compatible.
- Ruff lint: all checks passed. Ruff formatting: two files already formatted.
- Backend import/OpenAPI: title EncycloMEdia, empty paths, Python 3.13.17,
  isolated environment confirmed. Executable/prefix resolved inside `backend/.venv/`
  and differed from the base interpreter prefix.
- Both authoritative lockfile hashes were unchanged by verification.

## Clean dependency reproduction

Fresh `.scratch/frontend-clean/` received only the frontend manifest/lock;
fresh `.scratch/backend-clean/` received the backend manifest/lock/runtime declaration.
These directories had no existing environments or installed packages.

From root:

```powershell
npm.cmd --prefix .scratch/frontend-clean ci --offline --ignore-scripts --no-audit --no-fund
npm.cmd --prefix .scratch/frontend-clean ls --all
uv.exe --directory .scratch/backend-clean sync --locked --no-build --offline --python <verified-existing-python-3.13.17-executable>
uv.exe pip check --python .scratch/backend-clean/.venv/Scripts/python.exe
```

Passed: 162 npm packages and 15 backend packages installed into fresh locations,
using the populated project-local caches offline. Both dependency checks passed;
both copied locks matched the authoritative locks afterward. uv fell back from
hardlinking to copying in the scratch location; installation still succeeded.
This tests clean environments on Windows x64, not fresh network retrieval or a
Linux host. Scratch files are ignored, disposable verification artifacts.

## Loopback runtime checks and cleanup

Ports 5173 and 8000 were unavailable for bind; their owners were not identified
as project-owned, and were not stopped. Ports **5174** and **8001** were available
before task servers started; README uses those ports.

Actual checked startup entrypoints:

```powershell
# Working directory: frontend/
..\.tools\node\node.exe node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5174 --strictPort
# Working directory: backend/
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

These are the Vite/Uvicorn entrypoints wrapped by the README npm/uv development
commands. The task-local helper `python .scratch/verify_runtime.py` launched them
without visible windows and performed these assertions:

- `http://127.0.0.1:5174/`: HTTP 200, correct HTML title and root element.
- `http://127.0.0.1:5174/src/App.tsx`: HTTP 200, transformed starter module.
- `http://127.0.0.1:8001/openapi.json`: HTTP 200, correct title and no product routes.
- `http://127.0.0.1:8001/`: expected HTTP 404.

Successful run recorded frontend PID 32808 and backend launcher PID 37412. Both
owned process trees were stopped using `taskkill /PID <owned-pid> /T /F`, with
exit 0 and process-exit confirmation. Subsequent connection probes confirmed both
task ports closed. No task-started server remains running after that check.
No browser interaction, visual animation review, or phone access was tested.

## Failures, restrictions, and remaining limits

- Initial sandboxed HTTP/download requests failed DNS resolution. Supported narrow
  network escalation was used for official metadata and dependencies. A stalled
  task-owned npm resolver was identified and stopped before its successful retry.
- The first sandboxed npm install also reported cleanup EPERM while handling its
  network failure. The approved retry completed; full dependency checks and clean
  installation passed afterward. No manual deletion of source/work was performed.
- Sandboxed loopback requests failed with WinError 10013 and its cleanup wait timed
  out. Before the retry, scoped inspection found no matching task server processes;
  the same runtime check passed outside the sandbox and cleanup was verified.
- Ignore files were inspected: tools/caches/environments/builds/credentials are
  excluded, `.env.example` is explicitly permitted, and manifests/locks/source/docs
  are not broadly excluded. Functional `git check-ignore` is performed at the later
  Git checkpoint because repository initialization belongs to Stage 6.
- No application test suite, vulnerability audit, IGDB authentication/search,
  database schema/persistence, ranking, custom interface, Tailscale deployment,
  backup, or cross-platform installation was tested. Dependency installation is
  not a security audit. No credentials were requested or used, and no project data
  was uploaded to an audit service or remote repository.
- `docs/calc.png`, an existing `docs/verification.md`, and `docs/README.md` were absent
  at preflight. No existing protected asset/document was altered; no `docs/README.md`
  was created.

## Stage 5 documentation review

Verified 2026-12-02 against a SHA-256 baseline captured before documentation work:

- Expected and actual new paths matched: `docs/design-pipeline.md`,
  `prompts/01-project-setup.md`, `prompts/02-product-vision.md`,
  `prompts/03-igdb-integration.md`, and `handoffs/create-handoff.md`.
- Expected and actual pre-existing-file changes matched: only the generated
  `frontend/README.md` was reduced to scoped instructions/navigation. No source,
  manifest, configuration, or lock changed in Stage 5. Root README and AGENTS were
  already created during Stage 3. This newly created verification file then received
  this approved evidence addition; it was not a protected pre-existing document.
- All relative Markdown links resolved except `handoffs/current.md`, explicitly
  scheduled for Stage 7. That snapshot remains absent until the commit decision.
- Both reusable handoff prompts were preserved completely from the supplied
  workflow, normalizing only escaped list markers and excess blank lines.
- File maps and diagrams were checked against the actual files and current empty
  backend route map. Future IGDB/persistence/product flows are labeled as planned.
- No files were deleted, no extra documentation paths were added, and no
  `docs/README.md` or `docs/calc.png` was created. No unrelated work existed.
- Credential-pattern and credential-bearing-URL checks found no matches in the
  Markdown; manual review found no actual secrets or private URLs. Both IGDB
  example values remain empty. This targeted inspection is not a general security audit.

The check used Python's standard library to compare hashes, validate local links,
and inspect approved paths without installing a Markdown tool. Its local report is
`.scratch/documentation-results.json`; the durable result is recorded here.

## Stage 6 Git checkpoint review

Verified 2026-12-02 after Stages 3-5 passed. Read-only reinspection confirmed there
was still no enclosing repository. `git init --initial-branch=main .` initialized
the approved root without changing global configuration or switching an existing
branch. The repository root matched the selected project root. HEAD has no commit
yet; branch is `main`; no remote was configured or contacted.

Existing author name/email are configured (values deliberately omitted). Inspection
found no configured custom hooks/fsmonitor/signing helper and no active non-sample
hooks in the new repository. Existing system `core.autocrlf=true` was preserved;
Git emitted expected LF-to-CRLF working-copy notices during staging. No line-ending
configuration was changed.

Functional `git --no-optional-locks check-ignore --no-index -q -- <path>` checks:

- Exit 0 for all 11 probes: local tool, cache and scratch paths; frontend installed
  dependencies/build; backend environment/bytecode; real `.env` and `.env.production`;
  a future database file; and local-only frontend settings.
- Exit 1 for all 10 required-file probes: manifests, both locks, `.env.example`,
  root README/AGENTS, verification evidence, IGDB prompt, and handoff template.

The exact candidate set matched the approved 35-file scaffold/documentation scope.
All frontend source/assets matched the pinned official template byte-for-byte.
Every npm lock entry and Python distribution URL/hash was inspected: only official
npm/PyPI artifact hosts were used and hashes were retained. No unapproved product
code, personal database, credential file, generated build, or installed package
directory entered the candidate set.

Only those 35 explicit paths were passed to `git add -- <reviewed-paths>`.
The sandbox initially denied `.git/index.lock`; the supported narrow escalation
staged the reviewed paths successfully. It did not create a commit.

`git --no-optional-locks diff --cached --check` passed. The complete staged binary
diff was inspected and saved locally as ignored `.scratch/setup-staged.diff`.
Every staged blob was compared with its reviewed working copy (accounting for Git
line-ending normalization), all expected paths matched, targeted credential/URL
checks passed, and no unstaged/untracked source remained. This evidence addition
is included in the same verification file and restaged before requesting approval.

Proposed commit: `chore: initialize EncycloMEdia scaffold and project context`.
The commit itself remains **pending separate user approval**. Staged scope is 35
new files. `handoffs/current.md` is intentionally excluded from this initial commit
because Stage 7 writes it after the commit decision. No commit, push, publication,
deployment, or remote creation has occurred at this checkpoint.
