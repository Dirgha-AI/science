# Tamper corpus results

- cases: **92**
- matched expected verdict: **92**
- mismatched: **0**
- passed: **true**

| category | matched | total |
|---|---:|---:|
| clean | 6 | 6 |
| events | 12 | 12 |
| manifest | 6 | 6 |
| receipt | 19 | 19 |
| evidence | 8 | 8 |
| seal | 8 | 8 |
| canonical-receipt | 12 | 12 |
| legacy-receipt | 11 | 11 |
| cli | 10 | 10 |

| case | category | expected | actual | verdict |
|---|---|---|---|---|
| `clean-hmac-run` | clean | ok=True trust=hmac-verified seal=verified evidence=verified | ok=True trust=hmac-verified seal=verified evidence=verified | match |
| `clean-ed25519-run` | clean | ok=True trust=ed25519-verified seal=verified evidence=verified | ok=True trust=ed25519-verified seal=verified evidence=verified | match |
| `clean-ed25519-trust-store` | clean | ok=True trust=ed25519-verified seal=verified evidence=verified | ok=True trust=ed25519-verified seal=verified evidence=verified | match |
| `clean-loop-run` | clean | ok=True trust=hmac-verified seal=verified evidence=verified | ok=True trust=hmac-verified seal=verified evidence=verified | match |
| `clean-spec-reformatted` | clean | ok=True trust=hmac-verified seal=verified evidence=verified | ok=True trust=hmac-verified seal=verified evidence=verified | match |
| `clean-unsigned-chain-only` | clean | ok=True trust=chain-only seal=verified evidence=unchecked | ok=True trust=chain-only seal=verified evidence=unchecked | match |
| `event-score-edited` | events | ok=False errors~hash mismatch | ok=False trust=hmac-verified seal=verified evidence=verified errors=event 2: hash mismatch (tampered) | match |
| `event-type-edited` | events | ok=False errors~hash mismatch | ok=False trust=hmac-verified seal=verified evidence=verified errors=event 2: hash mismatch (tampered) | match |
| `event-budget-edited` | events | ok=False errors~hash mismatch | ok=False trust=hmac-verified seal=verified evidence=verified errors=event 4: hash mismatch (tampered) | match |
| `event-deleted` | events | ok=False errors~prev_hash chain broken | ok=False trust=hmac-verified seal=verified evidence=verified errors=event seq gap: expected 1, got 2; event 1: prev_hash chain broken; event seq gap: expected 2, got 3; event seq gap: expected 3, got 4; last_seq mismatch vs receipt | match |
| `event-reordered` | events | ok=False errors~prev_hash chain broken | ok=False trust=hmac-verified seal=verified evidence=verified errors=event seq gap: expected 1, got 2; event 1: prev_hash chain broken; event seq gap: expected 2, got 1; event 2: prev_hash chain broken; event 3: prev_hash chain broken | match |
| `event-appended` | events | ok=False errors~chain head mismatch vs receipt,last_seq mismatch vs receipt | ok=False trust=hmac-verified seal=verified evidence=verified errors=chain head mismatch vs receipt; last_seq mismatch vs receipt | match |
| `event-truncated` | events | ok=False errors~chain head mismatch vs receipt,last_seq mismatch vs receipt | ok=False trust=hmac-verified seal=verified evidence=verified errors=chain head mismatch vs receipt; last_seq mismatch vs receipt | match |
| `event-duplicated` | events | ok=False errors~seq gap | ok=False trust=hmac-verified seal=verified evidence=verified errors=event seq gap: expected 2, got 1; event 2: prev_hash chain broken; event seq gap: expected 3, got 2; event seq gap: expected 4, got 3; event seq gap: expected 5, got 4; last_seq mismatch vs receipt | match |
| `event-invalid-json` | events | ok=False errors~invalid JSON | ok=False trust=hmac-verified seal=verified evidence=verified errors=event 1: invalid JSON; event 2: prev_hash chain broken | match |
| `event-prev-hash-edited` | events | ok=False errors~prev_hash chain broken | ok=False trust=hmac-verified seal=verified evidence=verified errors=event 1: prev_hash chain broken; event 1: hash mismatch (tampered) | match |
| `event-hash-swapped` | events | ok=False errors~hash mismatch | ok=False trust=hmac-verified seal=verified evidence=verified errors=event 1: hash mismatch (tampered); event 2: prev_hash chain broken; event 2: hash mismatch (tampered); event 3: prev_hash chain broken | match |
| `events-missing` | events | ok=False errors~missing events.jsonl | ok=False trust=chain-only seal=unchecked evidence=unchecked errors=missing events.jsonl | match |
| `manifest-agent-edited` | manifest | ok=False errors~manifest hash mismatch vs receipt | ok=False trust=hmac-verified seal=verified evidence=verified errors=manifest hash mismatch vs receipt; event 0: prev_hash chain broken | match |
| `manifest-evaluator-hash-swapped` | manifest | ok=False errors~manifest hash mismatch vs receipt | ok=False trust=hmac-verified seal=failed evidence=verified errors=manifest hash mismatch vs receipt; event 0: prev_hash chain broken; seal mismatch: sealed evaluator (manifest <hash> != embedded <hash>); seal mismatch: evaluator_sha256 (manifest <hash> != current <hash>) | match |
| `manifest-swapped-other-run` | manifest | ok=False errors~manifest hash mismatch vs receipt | ok=False trust=hmac-verified seal=verified evidence=verified errors=manifest hash mismatch vs receipt; event 0: prev_hash chain broken | match |
| `manifest-missing` | manifest | ok=False errors~missing manifest.json | ok=False trust=chain-only seal=unchecked evidence=unchecked errors=missing manifest.json | match |
| `manifest-invalid-json` | manifest | ok=False errors~unreadable envelope metadata | ok=False trust=chain-only seal=unchecked evidence=unchecked errors=unreadable envelope metadata: Expecting property name enclosed in double quotes: line 1 column 2 (char 1) | match |
| `manifest-score-injected` | manifest | ok=False errors~manifest hash mismatch vs receipt | ok=False trust=hmac-verified seal=verified evidence=verified errors=manifest hash mismatch vs receipt; event 0: prev_hash chain broken | match |
| `receipt-head-swapped` | receipt | ok=False errors~chain head mismatch vs receipt | ok=False trust=chain-only seal=verified evidence=verified errors=chain head mismatch vs receipt; receipt signature invalid | match |
| `receipt-signature-bitflip` | receipt | ok=False errors~receipt signature invalid | ok=False trust=chain-only seal=verified evidence=verified errors=receipt signature invalid | match |
| `receipt-ed25519-signature-bitflip` | receipt | ok=False errors~ed25519 signature invalid | ok=False trust=chain-only seal=verified evidence=verified errors=ed25519 signature invalid | match |
| `receipt-signature-removed` | receipt | ok=False errors~malformed_core_receipt | ok=False trust=chain-only seal=verified evidence=verified errors=malformed_core_receipt | match |
| `receipt-scheme-downgraded` | receipt | ok=False errors~receipt is not ed25519-v1 but a public key was supplied | ok=False trust=chain-only seal=verified evidence=verified errors=receipt is not ed25519-v1 but a public key was supplied | match |
| `receipt-swapped-other-run` | receipt | ok=False errors~manifest hash mismatch vs receipt | ok=False trust=hmac-verified seal=verified evidence=verified errors=manifest hash mismatch vs receipt; chain head mismatch vs receipt | match |
| `receipt-replayed-into-other-run` | receipt | ok=False errors~manifest hash mismatch vs receipt | ok=False trust=hmac-verified seal=verified evidence=verified errors=manifest hash mismatch vs receipt; chain head mismatch vs receipt | match |
| `receipt-missing` | receipt | ok=False errors~missing receipt.json | ok=False trust=chain-only seal=unchecked evidence=unchecked errors=missing receipt.json | match |
| `receipt-invalid-json` | receipt | ok=False errors~unreadable envelope metadata | ok=False trust=chain-only seal=unchecked evidence=unchecked errors=unreadable envelope metadata: Expecting property name enclosed in double quotes: line 1 column 2 (char 1) | match |
| `receipt-last-seq-edited` | receipt | ok=False errors~last_seq mismatch vs receipt | ok=False trust=chain-only seal=verified evidence=verified errors=last_seq mismatch vs receipt; receipt signature invalid | match |
| `receipt-issued-at-edited` | receipt | ok=False errors~receipt signature invalid | ok=False trust=chain-only seal=verified evidence=verified errors=receipt signature invalid | match |
| `receipt-task-id-edited` | receipt | ok=False errors~receipt task_id mismatch vs manifest,receipt signature invalid | ok=False trust=chain-only seal=verified evidence=verified errors=receipt task_id mismatch vs manifest; receipt signature invalid | match |
| `receipt-unsigned-downgrade` | receipt | ok=False errors~receipt is unsigned but a key was supplied for verification | ok=False trust=chain-only seal=verified evidence=verified errors=receipt is unsigned but a key was supplied for verification | match |
| `receipt-wrong-hmac-key` | receipt | ok=False errors~receipt signature invalid | ok=False trust=chain-only seal=verified evidence=verified errors=receipt signature invalid | match |
| `receipt-wrong-ed25519-key` | receipt | ok=False errors~ed25519 signature invalid | ok=False trust=chain-only seal=verified evidence=verified errors=ed25519 signature invalid | match |
| `receipt-ed25519-verified-with-hmac-key` | receipt | ok=False errors~receipt is ed25519-v1 but an HMAC key was supplied for verification | ok=False trust=chain-only seal=verified evidence=verified errors=receipt is ed25519-v1 but an HMAC key was supplied for verification | match |
| `receipt-hmac-verified-with-pubkey` | receipt | ok=False errors~receipt is not ed25519-v1 but a public key was supplied | ok=False trust=chain-only seal=verified evidence=verified errors=receipt is not ed25519-v1 but a public key was supplied | match |
| `receipt-revoked-key` | receipt | ok=False errors~key_revoked | ok=False trust=chain-only seal=verified evidence=verified errors=key_revoked | match |
| `receipt-unknown-key-id` | receipt | ok=False errors~unknown_key_id | ok=False trust=chain-only seal=verified evidence=verified errors=unknown_key_id | match |
| `evidence-modified` | evidence | ok=False evidence=failed errors~evidence hash mismatch | ok=False trust=hmac-verified seal=verified evidence=failed errors=evidence size mismatch: evidence/evidence.json (25 != 27); evidence hash mismatch: evidence/evidence.json | match |
| `evidence-swapped` | evidence | ok=False evidence=failed errors~evidence hash mismatch | ok=False trust=hmac-verified seal=verified evidence=failed errors=evidence size mismatch: evidence/solver-result.json (134 != 112); evidence hash mismatch: evidence/solver-result.json | match |
| `evidence-deleted` | evidence | ok=False evidence=failed errors~evidence missing | ok=False trust=hmac-verified seal=verified evidence=failed errors=evidence missing: evidence/solver-result.json | match |
| `evidence-truncated` | evidence | ok=False evidence=failed errors~evidence size mismatch | ok=False trust=hmac-verified seal=verified evidence=failed errors=evidence size mismatch: evidence/evidence.json (25 != 22); evidence hash mismatch: evidence/evidence.json | match |
| `evidence-reordered` | evidence | ok=False evidence=failed errors~evidence hash mismatch | ok=False trust=hmac-verified seal=verified evidence=failed errors=evidence hash mismatch: evidence/evidence.json | match |
| `evidence-path-traversal` | evidence | ok=False evidence=failed errors~evidence path escapes run dir | ok=False trust=hmac-verified seal=verified evidence=failed errors=evidence path escapes run dir: ../escape.txt | match |
| `evidence-legacy-no-digest` | evidence | ok=True trust=hmac-verified seal=verified evidence=unchecked | ok=True trust=hmac-verified seal=verified evidence=unchecked | match |
| `evidence-malformed-digest` | evidence | ok=False evidence=failed errors~malformed digest metadata | ok=False trust=hmac-verified seal=verified evidence=failed errors=evidence evidence/evidence.json: malformed digest metadata | match |
| `seal-evaluator-modified` | seal | ok=False seal=failed errors~seal mismatch: evaluator_sha256 | ok=False trust=hmac-verified seal=failed evidence=verified errors=seal mismatch: evaluator_sha256 (manifest <hash> != current <hash>) | match |
| `seal-evaluator-deleted` | seal | ok=False seal=failed errors~seal check failed | ok=False trust=hmac-verified seal=failed evidence=verified errors=seal check failed: task dir missing evaluate.py: <work>/cases/seal-evaluator-deleted/task | match |
| `seal-task-modified` | seal | ok=False seal=failed errors~seal mismatch: task_sha256 | ok=False trust=hmac-verified seal=failed evidence=verified errors=seal mismatch: task_sha256 (manifest <hash> != current <hash>) | match |
| `seal-spec-modified` | seal | ok=False seal=failed errors~seal mismatch: spec_sha256 | ok=False trust=hmac-verified seal=failed evidence=verified errors=seal mismatch: spec_sha256 (manifest <hash> != current <hash>) | match |
| `seal-embedded-evaluator-modified` | seal | ok=False seal=failed errors~seal mismatch: sealed evaluator | ok=False trust=hmac-verified seal=failed evidence=verified errors=seal mismatch: sealed evaluator (manifest <hash> != embedded <hash>) | match |
| `seal-embedded-evaluator-deleted` | seal | ok=False seal=failed errors~sealed evaluator missing | ok=False trust=hmac-verified seal=failed evidence=verified errors=seal failed: sealed evaluator missing: sealed/evaluate.py | match |
| `seal-manifest-missing-pin` | seal | ok=False seal=failed errors~manifest missing evaluator_sha256 | ok=False trust=hmac-verified seal=failed evidence=unchecked errors=seal mismatch: task_sha256 (manifest <hash> != current <hash>); seal failed: manifest missing evaluator_sha256; seal mismatch: spec_sha256 (manifest <hash> != current <hash>) | match |
| `seal-legacy-run-unchecked` | seal | ok=True trust=hmac-verified seal=unchecked evidence=unchecked | ok=True trust=hmac-verified seal=unchecked evidence=unchecked | match |
| `canonical-ok` | canonical-receipt | ok=True trust=ed25519-verified reason=ok format=canonical | ok=True trust=ed25519-verified reason=ok format=canonical | match |
| `canonical-tampered-payload` | canonical-receipt | ok=False reason=payload_hash_mismatch format=canonical | ok=False trust=untrusted reason=payload_hash_mismatch format=canonical | match |
| `canonical-tampered-signature` | canonical-receipt | ok=False reason=signature_invalid format=canonical | ok=False trust=untrusted reason=signature_invalid format=canonical | match |
| `canonical-wrong-key` | canonical-receipt | ok=False reason=signature_invalid format=canonical | ok=False trust=untrusted reason=signature_invalid format=canonical | match |
| `canonical-unknown-key-id` | canonical-receipt | ok=False reason=unknown_key_id format=canonical | ok=False trust=untrusted reason=unknown_key_id format=canonical | match |
| `canonical-revoked-key` | canonical-receipt | ok=False reason=key_revoked format=canonical | ok=False trust=untrusted reason=key_revoked format=canonical | match |
| `canonical-embedded-public-key` | canonical-receipt | ok=False reason=unknown_format format=unknown | ok=False trust=untrusted reason=unknown_format format=unknown | match |
| `canonical-replayed` | canonical-receipt | ok=False reason=replay_detected format=canonical | ok=False trust=ed25519-verified reason=replay_detected format=canonical | match |
| `canonical-expected-mismatch` | canonical-receipt | ok=False reason=expected_mismatch format=canonical | ok=False trust=ed25519-verified reason=expected_mismatch format=canonical | match |
| `canonical-ingest-hmac-rejected` | canonical-receipt | ok=False reason=hmac_not_allowed format=core | ok=False trust=untrusted reason=hmac_not_allowed format=core | match |
| `canonical-ingest-unsigned-rejected` | canonical-receipt | ok=False reason=chain_only_not_allowed format=core | ok=False trust=untrusted reason=chain_only_not_allowed format=core | match |
| `canonical-ingest-no-trust-store` | canonical-receipt | ok=False reason=trust_store_required format=canonical | ok=False trust=untrusted reason=trust_store_required format=canonical | match |
| `legacy-labs-ok` | legacy-receipt | ok=True trust=ed25519-verified reason=ok format=labs | ok=True trust=ed25519-verified reason=ok format=labs | match |
| `legacy-labs-tampered` | legacy-receipt | ok=False reason=labs_verification_failed format=labs | ok=False trust=untrusted reason=labs_verification_failed format=labs | match |
| `legacy-contextdesk-ok` | legacy-receipt | ok=True trust=ed25519-verified reason=ok format=contextdesk | ok=True trust=ed25519-verified reason=ok format=contextdesk | match |
| `legacy-contextdesk-tampered` | legacy-receipt | ok=False reason=contextdesk_verification_failed format=contextdesk | ok=False trust=untrusted reason=contextdesk_verification_failed format=contextdesk | match |
| `legacy-core-ed25519-ok` | legacy-receipt | ok=True trust=ed25519-verified reason=ok format=core | ok=True trust=ed25519-verified reason=ok format=core | match |
| `legacy-core-ed25519-tampered` | legacy-receipt | ok=False reason=core_signature_invalid format=core | ok=False trust=untrusted reason=core_signature_invalid format=core | match |
| `legacy-core-hmac-ok` | legacy-receipt | ok=True trust=hmac-verified reason=ok format=core | ok=True trust=hmac-verified reason=ok format=core | match |
| `legacy-core-hmac-wrong-key` | legacy-receipt | ok=False reason=core_signature_invalid format=core | ok=False trust=untrusted reason=core_signature_invalid format=core | match |
| `legacy-core-unsigned` | legacy-receipt | ok=False reason=unsigned_dev_not_trusted format=core | ok=False trust=untrusted reason=unsigned_dev_not_trusted format=core | match |
| `legacy-embedded-key-untrusted` | legacy-receipt | ok=False reason=untrusted_key format=labs | ok=False trust=untrusted reason=untrusted_key format=labs | match |
| `legacy-revoked-key` | legacy-receipt | ok=False reason=key_revoked format=canonical | ok=False trust=untrusted reason=key_revoked format=canonical | match |
| `cli-verify-clean-hmac` | cli | exit_code=0 stdout~hmac-verified,"seal": "verified" | exit_code=0 | match |
| `cli-verify-clean-ed25519` | cli | exit_code=0 stdout~ed25519-verified,"seal": "verified" | exit_code=0 | match |
| `cli-verify-tampered` | cli | exit_code=1 stdout~hash mismatch | exit_code=1 | match |
| `cli-verify-unsigned` | cli | exit_code=1 stdout~UNTRUSTED | exit_code=1 | match |
| `cli-verify-unsigned-allow` | cli | exit_code=0 stdout~chain-only | exit_code=0 | match |
| `cli-verify-wrong-pubkey` | cli | exit_code=1 stdout~ed25519 signature invalid | exit_code=1 | match |
| `cli-verify-seal-failed` | cli | exit_code=1 stdout~seal mismatch: evaluator_sha256 | exit_code=1 | match |
| `cli-verify-embedded-evaluator-tampered` | cli | exit_code=1 stdout~seal mismatch: sealed evaluator | exit_code=1 | match |
| `cli-verify-trust-store` | cli | exit_code=0 stdout~ed25519-verified | exit_code=0 | match |
| `cli-verify-revoked-store` | cli | exit_code=1 stdout~key_revoked | exit_code=1 | match |
