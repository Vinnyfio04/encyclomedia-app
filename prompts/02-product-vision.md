# 02 - Product direction

Purpose: preserve the user's intended product and material revisions for future
feature planning, without treating them as implemented functionality.

Provenance: the user's product description and follow-up platform/stack/API answers
in this setup conversation, finalized 2026-12-02. This is a **normalized synthesis**,
not verbatim historical wording. It includes the explicit revision replacing
Nintendo playtime imports with manual entry. No prior or hidden chats were accessed.

Prerequisites: read `AGENTS.md`, `README.md`, `docs/design-pipeline.md`,
`docs/verification.md`, `03-igdb-integration.md`, and any current handoff. Obtain a
current scoped feature request before implementing any of this vision.

```text
Treat EncycloMEdia as the working title for a personal responsive web application.
The intended hosting target is a desktop reached from the user's phone over
Tailscale. The approved initial foundation uses a React/TypeScript/Vite frontend,
a primarily Python FastAPI backend, and SQLite as the initial server-side database.
Hosting is future work; do not install/configure Tailscale from this archived prompt.

Focus first on video games. Let the user manually add games, record playtime checked
by the user, and edit/correct personal data. Use IGDB for game search and metadata,
not for personal playtime. The earlier Nintendo playtime API idea is superseded;
do not use unofficial Nintendo APIs. Preserve a useful manual-entry path when a
game or metadata cannot be found; confirm its details during feature planning.

Eventually support the user's own review criteria and use recorded personal data
to derive favorite-game rankings. The criteria, weights, ranking formula, ties,
playtime units, and personal-data schema are not settled. Clarify those choices
before implementing dependent behavior; do not invent an algorithm.

The visual direction is a carefully styled, animated catalogue: game cover art
appears in the appropriate console's box or cartridge. The user will define a
limited set of consoles they have played. Examples in the initial vision included
PlayStation, Xbox, Switch/Switch 2, NES, SNES, N64, Game Boy, GameCube, Wii, and Wii U;
these examples are not a finalized allowlist. Clarify physical artwork versus the
played system and original-platform rules for retro/NSO games before implementing
those distinctions. Do not assume every game has cover art or a single platform.

Preserve freedom for advanced custom styling and animation. Determine the actual
visual design incrementally with the user; do not substitute a generic theme or add
animation libraries until a scoped requirement justifies them. Responsive phone
use, accessibility, reduced-motion behavior, and practical performance belong in
feature acceptance criteria when that interface is designed.

Movies and books are possible later expansions, not current implementation scope.
Do not create speculative services or a generalized media schema for them during
setup. Add features bit by bit after the verified foundation.

For each authorized feature, inspect current code/context, describe affected files,
resolve only material ambiguities, implement the agreed scope, verify meaningful
behavior plus relevant scaffold checks, and update approved context. Stop before
expanding into adjacent features or sensitive actions that lack current authority.
```
