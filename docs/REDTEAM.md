# Red-team wargame — gaps found & fixed (6 Dec 2026)

Method: adversarial review of our own trust claims, each gap proven with a
test before the fix. Tests: tests/test_redteam.py.

| # | Gap (attack) | Severity | Fix shipped |
|---|---|---|---|
| 1 | Forge a complete envelope + unsigned receipt from scratch; chain-only verify says ok=true — false confidence, incl. MCP endpoint trusting envelope-embedded pubkey | HIGH | VerifyReport.trust levels (chain-only/hmac-verified/ed25519-verified); CLI verify exits 1 on chain-only unless --allow-untrusted; forged-envelope test |
| 2 | Untrusted task dirs execute arbitrary evaluate.py as local code with no marker distinguishing shipped examples from imported code | HIGH | spec.trusted flag (default False; shipped examples true; interop imports false); loop records untrusted_task_warning; receipts from untrusted tasks carry no endorsement |
| 3 | Credential scan only covered *.py — payloads hid in .txt/.json data files programs read | MED | Scan covers .py/.json/.txt/.md/.toml; data-file test |
| 4 | task_id used in paths/templates accepted shell metacharacters (`x;rm ...`) | MED | Strict regex ^[A-Za-z0-9][A-Za-z0-9._-]*$ in validate_spec; injection test |
| 5 | Budget ledger trusted worker self-reported tokens (command worker can claim 0) | MED | meter_verified is provenance, not agreement: true only when the number was parsed from the provider's own usage block (prompt/completion/reasoning/cached tokens + model id), false with meter_reason when no usage came back, and a malformed block never collapses to zero; worker-claim agreement is reported separately as claim_match/discrepancy_pct. Residual: the parser only sees the body or log handed to it, so a provider console is still the outside check |
| 6 | Evaluator subprocess inherited secret-looking env (denylist era) | MED | Already fixed: allowlist-only env + cwd confinement + budget timeouts (M2/M4), docker mode available |

Deferred / accepted risks:
- Process-mode execution is still local code execution for trusted tasks;
  container isolation is opt-in (SCIENCE_SANDBOX=docker) and proven on
  dirgha-server only. Pilot gate: untrusted tasks must run in docker/cloud.
- MCP verify and the inspector now require a configured Ed25519 trust root
  (`SCIENCE_PUBKEY_FILE` / `--pubkey`) and reject chain-only or unsigned
  receipts; a pubkey inside a run directory is never trusted. Registry-signed
  packs (external key) remain the production path.
- Seal and evidence integrity are checked offline at verify (SC1): task/evaluator/
  spec re-hash against manifest pins with `--task-dir`; evidence files re-hash
  against `sha256` + `bytes` recorded in `evidence_attached`. Old runs without
  digests report `unchecked`, not verified.
- HMAC dev scheme remains for local dev; Ed25519 is the production scheme.
