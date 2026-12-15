# Changelog

All notable changes to Dirgha Science are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/); versions follow
[Semantic Versioning](https://semver.org/) (pre-1.0: minor additions are features).

## [Unreleased]

### Added

- Clean-room Mira replication (`labs/skills.py`, `radiomics_lite.py`, `survival.py`): skill registry + task routing, numpy radiomics-lite, stdlib Kaplan-Meier with Greenwood SE. Permissive alternatives verified (MONAI Apache-2.0, PyRadiomics BSD-3, lifelines MIT); study + plan in `docs/MIRA-REPLICATION.md`. No GPL code copied.
- External Mira provider (`labs/providers_mira.py`): process-boundary invocation of a user-installed `mira` binary (GPL-3.0 — never vendored), fail-closed without binary, placement-gated. Plan + licence verdict in `docs/MIRA-INTEGRATION.md`.
- `dirgha_science.labs` subpackage: JobSpec contracts + placement policy,
  sandbox providers/scheduler, trust receipts, experiment lifecycle,
  molecule/synthetic pipelines, and the vendored Context Desk whole-corpus
  evidence engine (see `docs/LABS.md`). Optional `labs` extra
  (pydantic + cryptography); core remains stdlib-only.
- `examples/medical-evidence` task pack: sealed evaluator scoring cited
  evidence maps (citation validity + verbatim quote fidelity); baseline
  conformance 1.0, broken control 0.0.
- `docs/LABS-ROADMAP.md`: peer comparison (Sakana AI Scientist, deep-research
  agents, autonomous labs) and the gaps to standing alone.

## [0.1.0] — 2026-12-06

First public release, published as **Dirgha Science** (repo `Dirgha-AI/science`,
distribution `dirgha-science`, import package `dirgha_science`).

### Added

- Sealed task contracts with hash-pinned evaluators and conformance gating
  (baseline must score; broken-program negative control must fail or score worse).
- Hash-chained, signed run envelopes (`manifest.json`, `events.jsonl`,
  `receipt.json`) with fully offline verification (`verify_run` / CLI `verify`).
- Receipt signing: HMAC-SHA256 dev scheme in the CLI (key file or
  `SCIENCE_KIT_KEY` env), Ed25519 (`ed25519-v1`) in the library via the optional
  `signing` extra; trust levels (`hmac-verified` / `ed25519-verified` /
  `chain-only`) are explicit, and the CLI rejects chain-only by default.
- Evidence packs (VeriQ schema): claims must cite evidence refs, assumptions must
  name sources, limitations are required.
- CLI: `init`, `conformance`, `run`, `verify`, `pack`, `paper`,
  `import-robin`, `problems` (list/board/sign, signed-only board enforcement).
- Agent/worker loop with step and wall-clock budget caps and a signed ledger;
  deterministic reference workers and a coding-agent command worker.
- Interop: Sakana v3 task import + Metriq export, Robin output ingest into
  sealed envelopes (see `docs/INTEROP-PROOF.md` for the public proof run).
- Examples: `circpack-mini`, `circpack5`, `quantum-grover`, `quantum-pack`
  (H₂O/STO-3G evidence pack), `h2o-evidence`.
- `LICENSE` (Apache-2.0), professional README, and `AGENTS.md` agent guide.

### Fixed

- Relative task paths: `load_task`/`run_evaluator` now resolve absolute paths,
  so `conformance examples/circpack-mini` works from any cwd (previously the
  evaluator subprocess mis-resolved `evaluate.py` and exited 2).

### Notes

- Internal development builds were versioned `0.2.0.dev0`; `0.1.0` is the first
  public release number.
- The internal monorepo sync-staging copy (`integration/sync-redteam/`) is no
  longer shipped in the public tree; it remains available via git history and
  can be re-staged from `dirgha_science/` (now the canonical package name).
