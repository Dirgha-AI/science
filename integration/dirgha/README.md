# M2 port staging — Dirgha monorepo integration

Status: DRAFT, staged in the standalone science-kit repo. Not yet applied
to the monorepo (port when the Dirgha tree lane is free; master coordinates).

## Apply steps (in Dirgha monorepo worktree)
1. Copy package: `science_kit/` + `pyproject.toml` → `packages/science-kit/`
   (keep version in sync with standalone repo; single source of truth is the
   standalone repo until extraction triggers hit — see FINAL-SPEC-ROADMAP).
2. Copy `science.ts` → `src/cli/subcommands/science.ts`.
3. Register in `src/cli/subcommands/index.ts`:
   - `import { scienceSubcommand } from './science.js';`
   - add `scienceSubcommand` to the `subcommands` array.
4. Add `packages/science-kit/**` to package.json `files` (or accept source-only
   dev installs for v0.3 and revisit at release packaging).
5. Verify: `npm run typecheck` (targeted), `dirgha science --help`,
   `dirgha science conformance examples/circpack-mini` from repo root,
   offline test suite unaffected (`npm run test:offline`).
6. Desktop Science view + control-plane mapping are separate M2 steps
   (reuse desktop/ app; runs/artifacts/approvals/scans surfaces exist).

## Design invariants
- Python package owns all science logic; TS verb is a launcher only.
- `dirgha submit-paper` migrates into `science paper` at port time
  (keep old verb as alias during transition).
- No new runtime deps for the TS side; Python deps stay optional extras
  (`signing`, `quantum`) in pyproject.
