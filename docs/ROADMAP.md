# Gap-closeout development roadmap (6 Dec 2026)

Remaining gaps after redteam wargame + M5 prep. Owners: L = this lane (agent),
F = factory lane, S = Salik gate. Acceptance = named test/gate per row.

| # | Gap | Owner | Fix | Acceptance gate | Status |
|---|---|---|---|---|---|
| G1 | Untrusted tasks run evaluators in-process (no container by default) | L | Docker-default for untrusted specs; sandbox_unavailable blocks paper | test_sandbox: untrusted+no-docker → blocked; trusted unchanged | ✅ integrated |
| G2 | Worker token claims self-reported, unverified | L | metering.py parses the provider's own usage block (prompt/completion/reasoning/cached tokens + model id) from a response body, JSONL log or SSE stream; meter_verified is provenance only, unmeasured runs carry meter_reason, and worker-claim agreement moved to claim_match | test_metering: usage block → verified with exact counts; no block → false + reason; malformed block → never zero | ✅ integrated |
| G3 | Monorepo divergence: standalone redteam+signing commits not in M42 tree | F (stage: L) | integration/sync-redteam staging patch + apply README | staged copy passes suite in clean venv; factory sync lane applies | ✅ integrated |
| G4 | GitHub Action verifier not applied to any repo | F | Copy integration/github-action/ into monorepo .github/workflows on sync lane | PR with forged receipt fails CI (demo run recorded) | ○ waits G3 |
| G5 | Desktop inspector in-app (post-merge polish) | F | Factory M37/M39/M41 shipped core; polish pass on integrated tree | inspector screenshot in release evidence | ◐ shipped core |
| G6 | Pilot pricing finals, Unitary video/submit, publishing, sends | S | Salik at signature/end | signed pilot / submitted grant | ○ gated |

Sequencing: G1+G2+G3 land first (this lane integrates + tests + commits),
then G3/G4 via factory sync lane on the integrated tree, G5 polish with
M31+ line, G6 whenever Salik chooses (video at end per instruction).
No item above requires Salik until G6.
