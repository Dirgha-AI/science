# Release evidence — historical 0.1.0 candidate (6 Dec 2026)

Built and proven in mlai cloud sandbox (fresh venv, Python 3.11):

- Install: `pip install .` in clean venv → OK
- Smoke: `dirgha-science --help` lists init/conformance/run/verify/pack/
  paper/import-robin/problems; `import dirgha_science` OK
- Wheel: `dirgha_science-0.1.0-py3-none-any.whl` (historical build artifact;
  rebuild from the current tree before publishing)
- SBOM (pip freeze in clean venv): zero runtime dependencies for the core
  package (extras: signing, labs, quantum).

Test evidence accumulated:
- Local: 26 passed + 1 skipped (docker, no daemon)
- mlai cloud: 11/11 at P1 + packaging proof at 0.1.0
- dirgha-server: 25/25 incl. live Docker sandbox test (Docker 29.10.1)

Current release tooling generates a deterministic signed manifest, SBOM,
licence scan, anchor proof, and external-review checklist; see
`docs/EXTERNAL-REVIEW.md`. Publishing remains owner-gated; this file is
historical evidence, not a release.
