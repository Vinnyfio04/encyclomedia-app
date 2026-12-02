# EncycloMEdia frontend

This directory contains the official create-vite 9.4.0 React/TypeScript starter,
with ESLint, exact direct dependency versions, a package lock, and project metadata.
The demonstration counter and artwork are framework starter content. No game UI,
backend request, database access, or IGDB integration is implemented.

Use the [root README](../README.md) for prerequisites, project-local tool selection,
locked installation, check/build commands, and loopback development commands.
Architecture lives in [the design pipeline](../docs/design-pipeline.md); actual
setup results and limitations live in [verification](../docs/verification.md).

From the repository root with local tools selected:

```powershell
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

`npm run build` includes TypeScript checking and generates ignored `dist/` output.
Dependencies are local to `node_modules/`; preserve `package.json` and
`package-lock.json`. The React plugin and ESLint configuration are the official
starter configuration. Custom product styling and animation choices are future work.
