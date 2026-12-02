# 01 - Bounded project setup

Purpose: establish reproducible tooling and durable context without implementing
product features.

Provenance: the user-supplied external `PROJECT-SETUP.md`, the user's explicit request
to execute it stage by stage, and the Stage 2 plan approved on 2026-12-02 in this
setup conversation. The original workflow was read completely; it remains an external
source, not a repository file. This is a **normalized, condensed prompt**, not a
verbatim copy or a new approval. No other chat history was accessed.

Prerequisites: explicitly authorized setup work; read applicable `AGENTS.md`,
`README.md`, relevant `docs/`, manifests/locks, this prompt library, and available
handoffs. For an existing scaffold, verify what is complete and work only on gaps.
Use the current checkout root; do not create a directory based on the project name.

```text
When explicitly asked to execute setup for EncycloMEdia, begin with read-only
inspection of the absolute project root, applicable instructions, files, Git root,
branch/HEAD/index/status/history, runtime paths/versions, and existing environments.
Preserve unrelated and staged work. Do not fetch or execute project scripts during
preflight. Distinguish passed, missing, partial, blocked, and not-applicable checks.

Propose a concrete plan and stop for current user approval before writing. Include
architecture, dependencies/purposes, isolated environments/locks, file-level scope,
exact documentation paths, verification, and any machine-level actions. Reuse
established choices. EncycloMEdia's initial approved foundation was React/TypeScript/
Vite with npm, Python/FastAPI/Uvicorn with uv, and SQLite as a future database choice.
Historical approval is context, not permission for new actions.

Keep setup to documentation, development configuration, dependency manifests/locks,
isolated environments, official starter files, and the minimal framework app.
Do not implement games, personal data, ranking, custom UI, API integration, schemas,
authentication, deployment, or external services. Explain direct dependencies and
review scripts/hooks before use. Resolve exact generator versions/options, verify
compatibility against official sources, and retain integrity hashes. Keep tools,
caches, generated output, and secrets project-local/ignored. Never alter global
settings or use administrator privileges automatically. Ask before required
machine-level changes, destructive actions, or scope expansion.

After approval, create only the agreed scaffold and environments. Verify required
structure, executable resolution, isolation, consistency, lockfile reproduction,
lint/type/build checks, ignore rules, and cleanup. Bind any task server to loopback
and stop only task-started processes. Do not add trivial tests or treat an empty
suite as behavioral proof. Record exact commands, working directories, results,
dates, skipped checks, failures, and limitations in the approved verification file.
Verify each stage before proceeding; diagnose and correct scoped failures first.

Create only approved durable documents: concise AGENTS.md and root README.md,
docs/design-pipeline.md, verification evidence, ordered major prompts with provenance,
handoffs/create-handoff.md, and handoffs/current.md at the final snapshot stage.
Use ASCII diagrams based on actual files/flow. Label future intentions. Do not create
docs/README.md; preserve an existing one, docs/calc.png, an existing
docs/verification.md, and unrelated files. If fresh evidence needs a supplementary
path, obtain approval for that exact documentation expansion first. Use canonical
links rather than duplicate logs. Check the documentation-only diff against its
baseline and approved paths before proceeding.

For full setup only, initialize Git at the approved root only if no enclosing
repository exists. Review and stage explicit setup paths, preserve unrelated index
contents, inspect the complete staged diff and relevant hooks/signing configuration,
and show the exact proposed commit scope/message plus verification results. Stop
for approval before creating the setup commit. Do not invent identity, change Git
configuration, switch branches, rewrite history, add remotes, push, publish, or deploy.

After the commit decision, create the approved final handoff snapshot using
handoffs/create-handoff.md. Record HEAD/status before its write and report status
afterward; do not auto-commit its own change. Report actual changes, checks and
limitations, environment/lock evidence, commit decision, final status, owned process
cleanup, and recommended next action. Stop at the setup boundary.

For a documentation-only request, plan and obtain approval for exact documentation
paths, then perform only that work. Do not change dependencies, application files,
Git state, or services. For handoff-only operations, use the corresponding reusable
prompt and its restrictions rather than rerunning the whole setup.
```
