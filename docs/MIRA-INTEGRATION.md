# Mira integration plan (2026-12-15)

Question: can Dirgha Science/Labs integrate Mira (open-source medical
research agent, `MIRA-Intelligence/mira`) wholesomely? This note records
the licence verdict, the integration shape that respects it, and the
staged plan.

## Licence verdict: GPL-3.0-or-later (not MIT)

Evidence (fetched 2026-12-15): repo `LICENSE` is the GPLv3 text; `pyproject.toml`
declares `license = {text = "GPL-3.0-or-later"}` and classifier
`License :: OSI Approved :: GNU General Public License v3 or later`.
GitHub reports `NOASSERTION` because the shipped LICENSE file is a short
wrapper, not the full GPL text — scanners will flag it; treat it as GPLv3+.

**Consequence:** Science/Labs are Apache-2.0. Copying or linking Mira code
into this repo would contaminate the distribution (GPL copyleft vs Apache
permissions are incompatible for combined works). No Mira files are
vendored here, ever, without a separate legal decision.

## Integration shape: external process provider (built)

`dirgha_science/labs/providers_mira.py` — `MiraProvider`:

- Invokes a **user-installed** `mira` binary (`mira` on PATH or `$MIRA_BIN`)
  as a separate process: `mira run --skill <tool> <inputs...>`.
- Fail-closed: missing binary → named denial before any spawn; placement
  policy runs first (`mira` registered as a *local* provider, so
  clinical/imaging data can never be cloud-placed through it).
- Output treated as untrusted: stdout hashed into `JobResult`, exit code
  recorded verbatim, receipts via the existing trust plane.
- Process-boundary only (argv/stdout/files). This is an engineering
  boundary, **not legal advice**; tighter coupling needs counsel.

Tests (offline, monkeypatched subprocess): command construction, missing
binary denial, stdout hashing, policy gates — `tests/labs/test_providers_mira.py`.

## What Mira brings (capabilities, not code)

- Medical imaging pipelines (MONAI: classification/segmentation/detection,
  5-fold CV), radiomics (PyRadiomics + feature selection), survival
  analysis (lifelines) as built-in skills.
- Model routing per sub-task; workspace sandboxing with read/write
  separation (agent reads skills, cannot edit framework source).

## Replication plan (ideas adopted clean-room, code never copied)

| Mira idea | Labs adoption | Status |
|---|---|---|
| Read/write separation in workspace | JobSpec placement + local provider temp workdir already; next: read-only input mounts flag on JobSpec | Design in policy; mounts = TODO |
| Skill registry (named medical skills) | `mira:<skill>` tool naming + future clean-room skill wrappers (own implementations over MONAI/PyRadiomics/lifelines, each licence-checked separately) | Provider built; wrappers pending |
| Model routing | Scheduler provider routing by data_class/cost (policy.decide already routes by placement) | Partial |
| Imaging/radiomics/survival execution | External MiraProvider now; clean-room wrappers later if deps (torch etc.) fit disk/policy | P1 done (adapter), live smoke owner-gated |

## Staged plan

- **P0 (done):** licence verdict + boundary design + fail-closed adapter + offline tests.
- **P1 (owner-gated):** live smoke — owner installs Mira (`pip install -e .` in
  their checkout; heavy deps incl. torch — disk check first), runs one
  `mira:radiomics`-style JobSpec locally, verifies receipt. No CI install.
- **P2:** clean-room skill wrappers for radiomics/survival statistics over
  permissive libraries, behind the same JobSpec tools, so Labs gains the
  capability without the GPL surface. Each dep licence-checked in-repo.
- **P3:** imaging task pack in Science idiom (`examples/medical-imaging`
  with sealed evaluator over synthetic DICOM fixtures) if P1/P2 prove out.

## Risks

- GPL contamination if any future contributor copies Mira code — mitigated
  by this doc + process-boundary-only provider + licence review in PRs.
- Mira is Alpha-stage (classifier: Development Status :: 3 - Alpha), 705
  files, large dependency surface (litellm, messaging SDKs) — treat as
  untrusted external tool; pin versions; hash outputs.
- `NOASSERTION` licence detection may trip compliance scanners; keep this
  note linked wherever the provider is mentioned.
