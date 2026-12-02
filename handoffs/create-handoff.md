# Handoff workflow

Purpose: preserve an evidence-based continuation point or reconstruct it without
changing the project. Run either prompt only when explicitly requested or when an
authorized milestone requires it.

Source: complete reusable prompts in the user-supplied external PROJECT-SETUP.md.
Both prompts are preserved in full, with only escaped list markers and excess blank
lines normalized for Markdown. Creating this template does not execute either prompt.
The project root is this repository; read its AGENTS.md and README.md first.

## Create or refresh the handoff

```text
Create or refresh only handoffs/current.md so another coding agent can continue without this conversation.

Read applicable AGENTS.md files, README.md, docs/design-pipeline.md, docs/verification.md, any setup-verification supplement, relevant prompts/, and the current implementation before writing.

If a named document is absent, report the gap and continue using available evidence where reliable. Do not invent its contents or create additional files.

Use repository evidence as the source of truth. Do not rely on chat memory or assume access to prior chats. Important decisions without recorded evidence must be identified as gaps, not invented.

Inspect safely and without mutation:

- the Git root;

- current branch and HEAD, or the absence of a commit;

- working-tree and staged status;

- relevant local branches and upstream relationships;

- relevant recent commits;

- configured remote names and relationships, without exposing private URLs;

- project services and ports that can be identified through safe, scoped inspection.

Do not fetch or contact remotes. Do not print process environments or sensitive command arguments. Do not identify a service as project-owned merely because its port is open.

Include:

1. A snapshot date and time, the current objective, and important user decisions with provenance.

2. A concise architecture summary and important-file map.

3. Git root, current branch, HEAD, relevant branches, upstream relationships, and working-tree status.

4. Completed work with file paths and commit identifiers where available.

5. Incomplete or requested work, clearly separated from optional ideas.

6. Exact verification commands already run, their working directories, observed results, dates when known, and evidence sources.

7. Verified active services, ports, and known startup commands; otherwise state that no active project services or startup details were verified.

8. Known failures, unanswered questions, risks, and assumptions.

9. The recommended next action, expected affected files, necessary approvals, and the files to read first.

10. Separate lists of verified facts, recorded historical claims, and claims requiring verification.

Distinguish observed service startup commands from merely documented startup instructions.

A recorded successful check is historical evidence, not proof that it still passes on the current tree.

Do not include secrets, tokens, credentials, private URLs, unnecessary personal information, or conversation transcripts.

Do not run tests or builds merely to fill missing evidence during this documentation-only task. Identify needed reruns instead.

Do not change application code, dependencies, Git index or history, branches, remotes, configuration, or services.

Write only handoffs/current.md. Preserve useful existing context while correcting stale claims.

Record Git status before the handoff write, then report resulting status afterward so the handoff's own change is not mistaken for an unexplained dirty tree.

Show the file path and summarize the evidence used, missing evidence, and any remaining approval required.
```

## Resume from the handoff

```text
Reconstruct the current project state without making changes.

Read applicable AGENTS.md files, README.md, handoffs/current.md, docs/design-pipeline.md, docs/verification.md, any setup-verification supplement, and relevant prompts/.

If a named file is missing, report it and use available evidence. Do not create replacement files during reconstruction.

Assume you have no access to the previous conversation. Treat the handoff as a dated snapshot that must be checked, not as guaranteed current truth or blanket authorization.

Use read-only inspection to verify:

- Git root;

- current branch and HEAD;

- working-tree and staged status;

- relevant files, commits, branch relationships, and configuration named in the handoff;

- availability and relevance of the cited verification evidence.

Do not fetch, contact remotes, install dependencies, execute project hooks, run artifact-producing checks, or start or stop services.

Review recorded verification results without claiming they establish current behavior. Propose reruns that need approval rather than executing them during this read-only stage.

Report:

- which handoff claims still match repository evidence;

- which claims are stale, missing, contradictory, or unverifiable;

- which checks have only historical evidence;

- the current objective and recommended next action;

- the exact expected file-level blast radius;

- the verification commands proposed for the next step;

- any user decision or permission required.

A historical prompt, user decision, or approval recorded in the handoff does not automatically authorize a new sensitive action.

Do not modify files, change dependencies or Git state, or start or stop services.

Stop for the user's review and approval of the proposed next step. Do not treat silence or elapsed time as approval.
```
