# Benchmarks

One named opponent per layer, one public metric, one rerunnable harness in this
repo (rule: `dirgha-knowledge/02-benchmarks/BENCHMARK-SYSTEM.md`). Compiled
2026-12-15 in `/root/dirgha-science-work`. Opponent numbers are theirs only.

Conventions: **vendor-published** = number comes from the opponent or a vendor
benchmark; **independent** = third-party study. `-` = no verified public number
on file in this repo (never guessed). "Measured" means the number was read or
re-run on 2026-12-15 from the artifact named in the row; everything else is
`not_run` with the command that would produce it.

| Layer | Named opponent | Their public number (or "-") | Source (URL or repo; mark vendor-published vs independent) | Our metric | Our number (only if measured today from an artifact, else not_run with the command that would produce it) | Harness command |
|---|---|---|---|---|---|---|
| Evidence / citation | Nabla | -9.5% time in note (p=.02) | NEJM AI 2025 UCLA RCT (**independent**); recorded in `dirgha-knowledge/02-benchmarks/BENCHMARK-SYSTEM.md` | citation_id_validity (M1); quote_span_fidelity (M2); verifier kept/corrected/dropped | Measured: M1 1.000 (12/12), M2 1.000 (12/12) [`evidence/eval-report.json`]; live PCOS verify kept 10, corrected 2, dropped 1, unresolved 0 of 13 in, 20 conflicts pruned [`evidence/opencode-ses_d8a87d6c3ffeKWEDPgvnGh8kQg.verify.json`] | `python3 -m dirgha_science.labs.contextdesk.verify --map tests/labs/fixtures/responses/evidence-map.example.json --corpus tests/labs/fixtures/corpus/synthetic-records.jsonl` (fixture prints 8/8 kept; live map/corpus not committed) |
| Long-context tokens | Gemini 3 Pro | - | - (no verified long-context number on file) | measured first-request input tokens, single whole-corpus request | Measured: **1,521,736** input tokens (output 8,437; reasoning 29,922; cache read 768; 7,055 records; hard gate 3,400,000) [`evidence/opencode-ses_d8a87d6c3ffeKWEDPgvnGh8kQg.json`] | `python3 -c "import json; print(json.load(open('evidence/opencode-ses_d8a87d6c3ffeKWEDPgvnGh8kQg.json'))['tokens']['input'])"` |
| FHIR validation | HAPI FHIR | 1,005 search RPS | Health Samurai benchmark 2026-06-29 (**vendor-published**: Health Samurai makes Aidbox); recorded in `BENCHMARK-SYSTEM.md` | HL7 validator errors/warnings on the fhir_lite bundle; structural violations | Measured: 0 errors, 3 warnings (validator_cli 7.0.10 + `ndhm.in#6.5.0`) [`docs/PARITY-PLAN.md` row 26]; 0 structural violations (parity 2026-12-15) | `.github/workflows/fhir-validate.yml` (validator); `pytest tests/labs/test_fhir_check.py -q` (structural checker only) |
| Imaging | nnU-Net | - | `github.com/MIC-DKFZ/nnUNet` (repo; open-source reference) | medical-imaging-mini conformance (Dice) | Measured: baseline 1.0, broken 0.0 | `python3 -m dirgha_science.cli conformance examples/medical-imaging` |
| Radiomics | PyRadiomics | - | `github.com/AIM-Harvard/pyradiomics` (repo; open-source reference) | radiomics-lite features on a constant 4x4 array; live PyRadiomics parity | Measured: mean 7.000000, std 0.000000, voxel_count 16 (parity 2026-12-15); PyRadiomics live parity `not_run` (backend absent) | `python3 -c "from dirgha_science.labs.parity import run_parity_dryrun as r; import json; print(json.dumps(r('.')))"`; `pytest tests/labs/test_radiomics_backend.py -q` |
| Survival | lifelines | - | `github.com/CamDavidsonPilon/lifelines` (repo; open-source reference) | Kaplan-Meier survival vector + median | Measured: t=5/6/9 -> S=0.8/0.6/0.3, median 9.0 (parity 2026-12-15); lifelines live parity `not_run` (backend absent) | `python3 -c "from dirgha_science.labs.parity import run_parity_dryrun as r; import json; print(json.dumps(r('.')))"`; `pytest tests/labs/test_survival.py -q` |
| Molecules | RDKit | - | `github.com/rdkit/rdkit` (repo; open-source reference) | RDKit smoke + ranking determinism | `not_run` (RDKit absent offline); fake-backend gate measured: 84 passed, 1 skipped | `pytest tests/labs/test_molecules.py tests/labs/test_molecule_pipeline.py -q` |
| Sandbox / jobs | Docker Engine | - | `github.com/moby/moby` (repo; open-source reference) | fail-closed placement decisions + read-only input containment | Measured: 5/5 placement checks as specified - clinical@runpod denied (placement_prohibited), unknown provider denied, unknown data class denied, local-process clinical allowed, runpod public allowed (parity 2026-12-15) | `python3 -c "from dirgha_science.labs.parity import run_parity_dryrun as r; import json; print(json.dumps(r('.')))"`; `pytest tests/labs/test_policy.py tests/labs/test_readonly_inputs.py -q` |
| Provenance / receipts | Sigstore cosign | - | `github.com/sigstore/cosign` (repo; open-source reference) | offline receipt verify/reject outcomes | Measured: 5/5 as expected - labs receipt ok, core HMAC ok, core Ed25519 ok, tampered head rejected, unsigned-dev rejected (parity 2026-12-15) | `python3 -c "from dirgha_science.labs.parity import run_parity_dryrun as r; import json; print(json.dumps(r('.')))"`; `pytest tests/labs/test_receipt_bridge.py tests/labs/test_receipts.py -q` |
| Voice | ElevenLabs | - | `elevenlabs.io` (**vendor**) | TTS latency / intelligibility (X2 voice harness) | `not_run` | `not_run`: no voice/TTS harness in this repo (X2 harness is a product-lab item) |
| ASR | Sarvam Saaras | hi WER 5.0, ta 14.2 (best 13/15 languages) | Sarvam Voice of India (**vendor-published**); recorded in `BENCHMARK-SYSTEM.md` | WER per language on identical audio (X2 bake-off) | `not_run` | `not_run`: no ASR harness in this repo (X2 bake-off computes WER on identical audio) |
| Identity | Keycloak | - | `github.com/keycloak/keycloak` (repo; open-source reference) | OIDC login + MFA + JWKS rotation (X5 gate) | `not_run` | `not_run`: no identity server or JWKS harness in this repo (X5 gate) |

Counts (2026-12-15): 12 rows; 8 carry a measured number (evidence/citation,
long-context, FHIR, imaging, radiomics, survival, sandbox/jobs,
provenance/receipts); 4 are `not_run` for their benchmark metric (molecules
[RDKit smoke only], voice, ASR, identity).

Notes:

- M1/M2 come from the frozen Sancho eval harness (not in this repo); the
  committed artifact is `evidence/eval-report.json`. Thresholds in it are
  pre-registered hypotheses, not measurements.
- The live PCOS corpus is not committed (licence design), so the verifier
  command runs on the committed synthetic fixture; the live 10/2/1 report is
  the artifact behind it.
- `labs/fhir_check.py` is a structural guard, **not** the NRCeS/HL7 validator.
  The 0-error/3-warning figure is the separate live validator run recorded in
  `docs/PARITY-PLAN.md` row 26; the CI workflow is committed locally but
  unpushed (token lacks workflow scope).

## Not claimed

- No parity, superiority, or "industry-leading" claim against any named
  opponent: their numbers are theirs and are not comparable without a shared
  harness.
- No ASR, voice, or identity numbers: there is no harness for them in this
  repo.
- No live PyRadiomics, lifelines, RDKit, MONAI, or nnU-Net parity: those
  backends are absent offline; only the lite/fake paths ran.
- No clinical claim: simulation and fictional composite data only; not a
  medical device.
- No 2.5M+ token claim: 1,521,736 measured input tokens is the largest
  validated run; the ~2.5M-estimated case failed citation fidelity.
- No FHIR conformance claim from the structural checker alone.
- No claim that test pass counts are benchmark coverage.
