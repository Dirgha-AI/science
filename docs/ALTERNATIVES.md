# Alternatives study: reliable open-source foundations (2026-12-15)

Candidate foundations for Labs capabilities, licence-verified via the
GitHub API on 2026-12-15. Rule: Apache-2.0/MIT/BSD may be adopted as
dependencies or patterns; copyleft (GPL/AGPL) = external process only,
never vendored into this Apache-2.0 repo.

## Medical imaging (DL pipelines)

| Project | Licence | Stars | Role in stack |
|---|---|---:|---|
| MONAI (`Project-MONAI/monai`) | Apache-2.0 | 8,919 | Imaging frameworks, model zoo, federated learning |
| nnU-Net (`MIC-DKFZ/nnUNet`) | Apache-2.0 | 9,127 | Self-configuring segmentation (MICCAI-standard baseline) |

Adoption path: optional `medical` extra (owner-approved installs; torch-scale
footprint). Until then the `imaging` route stays `external:pending` and the
clean-room lite skills cover radiomics/survival.

## Radiomics

| Project | Licence | Stars | Role |
|---|---|---:|---|
| PyRadiomics (`AIM-Harvard/pyradiomics`) | BSD-3-Clause | 1,472 | Reference IBSI feature extraction |

Clean-room lite already in tree (`radiomics_lite.py`, numpy); PyRadiomics
backend plugs in behind the same `radiomics` skill interface when installed.

## Survival analysis

| Project | Licence | Stars | Role |
|---|---|---:|---|
| lifelines (`CamDavidsonPilon/lifelines`) | MIT | 2,632 | KM, Cox PH, AFT models |
| scikit-survival (`sebp/scikit-survival`) | GPL-3.0 | 1,337 | **External only** — copyleft, do not vendor |

Clean-room Kaplan-Meier already in tree (`survival.py`, stdlib); lifelines
backend plug-compatible. Cox models need lifelines (MIT) when approved.

## Deep research agents

| Project | Licence | Stars | Role |
|---|---|---:|---|
| GPT-Researcher (`assafelovic/gpt-researcher`) | Apache-2.0 | 31,183 | Iterative search → report loop; pattern reference for the deep-research toolkit (roadmap item 1) |
| Khoj (`khoj-ai/khoj`) | AGPL-3.0 | 38,445 | **External only** — copyleft |

## Privacy transport for inference (checked 2026-12-15)

| Project | Licence | Stars | Role |
|---|---|---:|---|
| `vbuterin/lunarproxy` | none reported | 16 | Go daemon fronting an OpenAI-compatible API over zkAPI (private paid inference), Tor/ShadeNet transports, and prompt rewriting. Created 2026-12-12, alpha. |

Relevance: a future *anonymous routing* option for Labs providers
(placement policy would still gate by data class; anonymity is a transport
property, not a placement permission) and a payments pattern adjacent to
Abundance (private paid inference). Not adoptable as a dependency today:
no licence (all rights reserved by default — external process only if ever
used), alpha transports, prompt rewriting would break verbatim-citation
discipline if applied to evidence prompts. Recorded for later; no code
integration.

## Recently checked and excluded for now

- TorchXRayVision (`mlmed/torchxrayvision`): GitHub licence reports
  NOASSERTION — do not adopt until licence is clarified upstream.
- Any GPL/AGPL agent framework: external-process invocation at most, with
  the same fail-closed provider pattern used for cloud adapters.

## Build order (unchanged from LABS-ROADMAP)

1. Deep-research loop v1 over Apache-2.0 patterns (connectors → archive →
   Context Desk synthesis → verifier gate).
2. `medical` extra adapters: PyRadiomics (BSD-3), lifelines (MIT),
   MONAI/nnU-Net task pack (`examples/medical-imaging`, sealed evaluator).
3. Each adoption: licence line in PR + offline tests + eval numbers.
