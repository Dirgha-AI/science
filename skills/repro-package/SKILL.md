---
name: repro-package
description: Use when a finished run has to leave the machine — assemble its artifacts, receipt, evidence map and environment lock into one package indexed by sha256 so a stranger can rebuild it, then verify the package offline before it is cited, attached to a paper or handed to a reviewer.
---

# Reproducibility package

A run that cannot be rebuilt is an anecdote with extra steps. A package is the
run plus everything a stranger needs to disagree with you: the artifacts, the
signed receipt, the evidence map, the environment, and an index that proves
nothing changed in transit.

## When to use

- A run is about to be cited in a paper, a report or a brief.
- A reviewer asks for the data behind a figure.
- Work moves from one machine, cluster account or person to another.
- Before an archival step: a package is what an archive can verify years later.

## The package layout

```
pkg/
  package.json          # index: every member, its sha256 and byte count, and the trust level
  README.md             # the exact commands that rebuild the run
  run/
    run.json            # the run record
    evidence-map.json   # what the run proved, claim by claim
    manifest.json       # artifacts pinned by digest, written by the engine
    receipt.json        # the signature over that manifest
    verify-report.json  # what `verify` said, so the reader does not have to trust the README
  env/
    environment.json    # python version, platform, pinned package versions, git sha
  scripts/
    rebuild.sh          # the commands, in order, with the verify at the end
```

## Workflow

1. **Verify the run first.** A package of an unverified run packages the
   problem:

```bash
python -m dirgha_science.cli verify runs/<name> --key-file key.bin
```

   Record what it printed. `trust` must be `ed25519-verified`, or
   `hmac-verified` for a dev key. `chain-only` and `unchecked` are not evidence
   and the package refuses them.

2. **Freeze the environment.** `py -V`, `platform.platform()`, the pinned
   versions of every imported package that affects numbers, and the git sha of
   the code that ran. Without it, "it reproduces" dates quickly.

3. **Copy, do not reference.** Every member is copied into `pkg/` and hashed
   with sha256 over the bytes held. A path pointing at a directory that will be
   cleaned proves nothing.

4. **Write `package.json`** with the members, their digests, the trust level
   from step 1, and `index_sha256` over the digest map. For large data keep the
   bytes in the artifact store and pin them by digest instead:

```bash
python -m dirgha_science.cli artifacts add ./figures/fig2.png --id fig2
python -m dirgha_science.cli artifacts verify store --manifest-sha256 <digest>
```

5. **Check the package cold**, from a different directory, with no network:
   re-hash every member against `package.json`, and re-run `verify` on the
   packaged `run/` directory. The eval does exactly this:

```bash
py tools/skill_evals.py --skill repro-package
```

6. **Record the package digest** in the paper or report next to the figure it
   supports, so a reader can confirm they hold the same bytes.

## Refusals

- Refuse if `verify-report.json` is absent or its `trust` is `chain-only` or
  `unchecked`.
- Refuse if any member's recomputed digest differs from `package.json`: that is
  a changed artifact, not a packaging detail.
- Refuse if `evidence-map.json` is missing — a run with no evidence map is a
  log, and a log cannot be disputed claim by claim.
- Refuse to package from a directory outside the run: files loose on a desktop
  are not provenance.
- Never commit a private key or `.env` into a package; the receipt carries the
  public key and `key_id` only.

## Eval

`py tools/skill_evals.py --skill repro-package` runs five cases offline: a
complete run with a verified receipt produces a package whose index is stable, a
missing receipt is refused, a member edited after packaging is caught by digest,
`chain-only` trust is refused, and a package with no environment lock is
refused.
