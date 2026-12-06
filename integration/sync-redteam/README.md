# sync-redteam — standalone → monorepo sync delta staging

## Purpose

Stage the standalone `science-kit` changes made since the M42-synced
snapshot (`64ad411`) so the next factory sync lane can apply them to the
monorepo copy at `packages/science-kit/` without diffing the standalone
repo by hand.

Underlying commits in this delta:

- `01079dc` — signed-board enforcement (`require_signed` filter + CLI flags)
- `65b24a9` — redteam hardening: trust levels on verify (chain-only
  rejected by CLI), trusted-task markers + warnings, scan data files,
  `task_id` regex, `token_source` honesty

This directory is a staging area only. Nothing here is imported or run
from this path; it is a copy-over package for the sync lane.

## File inventory method

Changed files were listed with:

```sh
git diff --name-only 64ad411..HEAD
```

That produced 14 paths. Current working-tree versions of the
CODE/TEST/SPEC files were copied (shell `Copy-Item`, directories created
as needed, `__pycache__` skipped) into
`integration/sync-redteam/packages/science-kit/<same relative path>`,
mirroring the monorepo layout — e.g.
`science_kit/loop.py` → `packages/science-kit/science_kit/loop.py`.

### Staged (13 files)

- `science_kit/cli.py`
- `science_kit/envelope.py`
- `science_kit/interop.py`
- `science_kit/loop.py`
- `science_kit/problems.py`
- `science_kit/scan.py`
- `science_kit/task.py`
- `tests/test_problems.py`
- `tests/test_redteam.py`
- `examples/circpack-mini/spec.json`
- `examples/circpack5/spec.json`
- `examples/h2o-evidence/spec.json`
- `examples/quantum-grover/spec.json`

All staged copies were hash-checked against their sources.

### Excluded (1 file at staging time)

- `docs/REDTEAM.md` — business documentation (`docs/*.md`), excluded by
  design; it is not CODE/TEST/SPEC and does not belong in
  `packages/science-kit/`. Carry it separately if the monorepo needs it.
  (Any other `docs/*.md` appearing in a re-run of the diff, e.g.
  `docs/ROADMAP.md` from a later docs-only commit, is excluded on the
  same basis.)

No `integration/**` files appeared in the diff, and no `__pycache__`
artefacts were copied.

## Apply steps (sync lane, in the monorepo worktree)

1. On the sync-lane branch, copy the staged tree over the monorepo package:

   ```sh
   cp -r integration/sync-redteam/packages/science-kit/. packages/science-kit/
   # Windows/PowerShell equivalent: Copy-Item -Recurse integration\sync-redteam\packages\science-kit\* packages\science-kit\
   ```

2. Run the Python test suite for the package (from `packages/science-kit/`):

   ```sh
   python -m pytest tests/
   ```

3. Run the TypeScript typecheck if available in the monorepo:

   ```sh
   npm run typecheck   # or the worktree's equivalent script
   ```

   Skip only if the worktree has no such script/target.

4. Review the resulting diff in the monorepo (`git diff packages/science-kit/`)
   to confirm it matches this staged inventory and nothing else crept in.

5. Commit on the sync lane branch (do not commit from the standalone repo
   staging area). Suggested message should reference the source commits
   `01079dc` and `65b24a9`, e.g.:

   ```sh
   git add packages/science-kit/
   git commit -m "sync(science-kit): apply standalone delta 64ad411..65b24a9 (signed-board + redteam)"
   ```

## Caution: spec.json trusted-flag changes

The four staged `examples/*/spec.json` files carry trusted-flag/trust-level
changes from the redteam commit. Applying them is not a pure code copy:
after copying, **re-run conformance on the examples** (the package's
conformance/verify checks over each example) and confirm the expected
trust levels, warnings, and any chain-only rejections now fire as intended
before committing. Do not commit the `spec.json` changes on code tests alone.
