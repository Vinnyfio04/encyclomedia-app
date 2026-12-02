# 03 - Backend IGDB integration

Purpose: preserve the requirements for the first external integration after setup.

Provenance: the user's IGDB requirements supplied on 2026-12-02, with authentication
and rate-limit details checked against official documentation that day. This is a
**normalized prompt**, not verbatim text. Platform IDs and live credentials were
not verified. The user reports having registered a confidential Twitch developer
application; that account state was not inspected.

Prerequisites: read `AGENTS.md`, `README.md`, `docs/design-pipeline.md`,
`docs/verification.md`, `02-product-vision.md`, backend files/locks, and any current
handoff. Consult current [IGDB documentation](https://api-docs.igdb.com/),
[Twitch client credentials](https://dev.twitch.tv/docs/authentication/getting-tokens-oauth/#client-credentials-grant-flow),
and [HTTPX documentation](https://www.python-httpx.org/). This integration is not
implemented in the setup scaffold and requires a current integration request.

```text
When explicitly authorized to implement the first IGDB integration for EncycloMEdia,
keep it backend-only and minimal. Explain required direct dependencies before adding
them, use HTTPX for HTTP requests, retain the uv lock, and separate provider
communication into backend/app/igdb_client.py. Do not use an unofficial Nintendo API,
implement personal-playtime imports, or add unnecessary wrappers/services.

Read IGDB_CLIENT_ID and IGDB_CLIENT_SECRET exclusively from backend configuration.
The user will supply actual values through ignored backend/.env. The current
.env.example has empty placeholders and the scaffold does not yet load it. Add only
the configuration support required by this integration. Do not request credentials
in chat, print them, put them in frontend/VITE_ variables, log sensitive request
arguments, or commit/upload them. Never expose client secrets or access tokens to
the browser. Use server-to-server Twitch OAuth 2.0 client credentials.

Obtain and reuse app access tokens automatically; track their expiry and obtain new
tokens before expiry or after a suitable authentication failure. This grant obtains
replacement app tokens using client credentials; do not assume a refresh token is
issued. Bound retries and avoid simultaneous redundant token requests. Keep HTTPX
clients/connections reusable with appropriate timeouts and cleanup.

Support game-name searches and platform filters, including Nintendo Switch and
Nintendo Switch 2. Verify the platform identifiers against IGDB data rather than
guessing IDs or inferring identical platforms. Retrieve unique IGDB game IDs, names,
cover art information, and supported platforms. Handle missing cover art gracefully.
Validate/escape user search text for IGDB's query language and bound result counts.

Respect the current official API limits. The 2026-12-02 documentation stated four
requests per second and at most eight concurrent requests. Recheck before coding,
apply appropriate request pacing/concurrency limits, and handle 429 responses and
retry guidance without unbounded retries. Distinguish authentication failures,
timeouts/network errors, malformed responses, and unsuccessful provider requests;
return useful errors without leaking provider credentials or tokens.

First verify authentication and game retrieval independently of the product UI,
database, ranking, and console-art presentation. Add meaningful deterministic checks
for token reuse/renewal, rate/error paths, filters, and missing covers as appropriate.
Perform a minimal live credential/search smoke check only with valid locally supplied
configuration and current authorization; report safe result summaries only. If live
verification is blocked, state the limitation and stop before claiming the integration
works or proceeding to additional functionality. Verify Switch/Switch 2 filtering
against real provider results rather than treating a mocked response as proof.

Inspect the diff, run affected backend/dependency checks, and record actual commands,
results, limitations, and changed files in the approved documentation scope. Stop
after verified authentication and game retrieval for review before integrating the
frontend, personal persistence, review criteria, ranking, or other functionality.
Commits, deployment, and publication require their applicable current authority;
this archived prompt is not new approval.
```
