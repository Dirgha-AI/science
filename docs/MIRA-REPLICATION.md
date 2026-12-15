# Mira replication plan (clean-room, 2026-12-15)

Mira (`MIRA-Intelligence/mira`, GPL-3.0-or-later) is **not** copied into
this Apache-2.0 repo. This note records the architecture study and the
clean-room replication built inside `dirgha_science.labs`, feature by
feature, with permissive alternatives verified from GitHub on 2026-12-15.

## Mira architecture (studied, not copied)

`mira_engine/` (267 files): agent loop (`agent/loop.py`, `base_loop.py`,
`runner.py`), model routing (`agent/routing.py`), skill system
(`agent/skills.py`, `skill_plugins.py`, `tools/skill.py`, `skills/`),
filesystem/shell guards (`agent/filesystem.py`, `agent/shell.py`) enforcing
read/write separation, subagents, memory, token accounting; `api/server.py`,
`bus/`, `channels/` (chat integrations), `account/` (device OAuth).
Built-in medical skills: medical-image-analysis (MONAI DL pipelines),
radiomics (PyRadiomics), survival-analysis (lifelines). Alpha status;
heavy dependency surface (litellm, messaging SDKs).

## Alternatives per feature (licence-verified)

| Mira feature | Permissive alternative | Licence | Replication status |
|---|---|---|---|
| Medical imaging DL pipelines | MONAI (`Project-MONAI/MONAI`, 8.9k stars) | Apache-2.0 | Not replicated in-code (torch-scale deps, disk-gated); external Mira provider covers execution today (`providers_mira.py`) |
| Radiomics extraction | PyRadiomics (`AIM-Harvard/pyradiomics`, 1.5k stars) | BSD-3-Clause | **Replicated clean-room lite**: `radiomics_lite.py` (shape + first-order + GLCM-lite, numpy). PyRadiomics backend plugs in behind same interface when installed |
| Survival analysis | lifelines (`CamDavidsonPilon/lifelines`, 2.6k stars) | MIT | **Replicated clean-room**: `survival.py` Kaplan-Meier product-limit + Greenwood SE + median (stdlib). lifelines backend plug-compatible |
| Skill registry + routing | — (pattern) | — | **Replicated**: `skills.py` registry (fail-closed dispatch) + task routing table (`evidence->opencode`, `radiomics/survival->skill:*`, `imaging->external:mira`) |
| Workspace read/write separation | — (pattern) | — | Partially replicated: placement policy + temp-workdir local provider. Read-only input mounts on JobSpec = next step |
| Model routing | — (pattern) | — | Routing table by task kind; policy.decide gates placement separately |
| Chat channels / account OAuth | — | — | **Rejected**: out of scope for a verification-first research core |

## Build order from here

1. **Done:** skill registry + router, radiomics-lite, Kaplan-Meier,
   external Mira provider (fail-closed), offline tests (11 new).
2. **Next:** read-only input semantics in the local provider (snapshot
   input hashes, run in temp workdir, verify inputs unchanged after) —
   Mira's separation as a testable Labs property.
3. **Backends when deps are approved:** PyRadiomics/lifelines adapters in
   `medical` extra (BSD/MIT, no GPL surface); MONAI imaging task pack
   (`examples/medical-imaging`, sealed evaluator over synthetic DICOM).
4. **Eval gate each step:** feature parity spot-checks vs reference libs on
   synthetic fixtures (hand-checked values committed as tests, as today).

## Licence guardrails

- GPL code never enters this repo (see `docs/MIRA-INTEGRATION.md`).
- New deps require a licence line in the PR (allowlist: Apache-2.0, MIT,
  BSD family; anything copyleft = external-process only).
- This doc is an engineering study, not legal advice.
