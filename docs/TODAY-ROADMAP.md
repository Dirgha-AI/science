# Today roadmap — zero Salik involvement (5 Dec 2026)

Rule: agents execute everything below autonomously. Salik-gated items
(Unitary video/submit, pilot pricing, GitHub push/publish, sends,
merge decisions) are excluded by design today.

## Block 1 — Sync-delta staging (standalone → monorepo, tests 22→26)
- Diff standalone science-kit vs monorepo snapshot (02ec067): changed files =
  scan.py, sandbox.py, controlplane.py, inspector.py, loop/task/cli/interop edits.
- Stage copies under `integration/sync-v26/` + apply README (no monorepo writes;
  M31 lane owns that tree today).
- Gate: staged copy passes full suite in clean cloud venv (pip install .).

## Block 2 — Release-candidate proof (offline release pack)
- Clean cloud venv: `pip install .` → `dirgha-science conformance/run/verify`
  smoke on circpack-mini + quantum-grover; record wheel SHA256 + SBOM
  (pip freeze) into docs/RELEASE-EVIDENCE.md.
- Gate: clean-room smoke green; hashes recorded (no publishing).

## Block 3 — Inspector demo asset
- Screenshot the standalone inspector (headless Chrome, puppeteer-core
  pattern) serving ../science-runs → docs/assets/inspector.png.
- Gate: PNG exists; verify endpoint visible working in page.

## Block 4 — Hardening records
- CONSTRAINTS update: docker proof (done), inspector sync-exclusion note
  (.tmp-test not synced — tarball bring pattern), wheel build notes.
- Gate: constraints committed.

## Block 5 — Evidence & comms (autonomous by protocol)
- Append milestones to parent EVIDENCE.md; notify master session with
  commit hashes + test counts; master audits asynchronously.

## Explicitly NOT today (Salik-gated)
- Unitary microgrant submit + 2-min video (end-of-run per Salik).
- Pilot pricing / SOW amounts. GitHub push/publish/PR. Outreach sends.
- M29/M31 merge verdicts (master lane owns; we consume outcomes only).
