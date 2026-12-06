# Release evidence — v0.2.0.dev0 candidate (6 Dec 2026)

Built and proven in mlai cloud sandbox (fresh venv, Python 3.11):

- Install: `pip install .` in clean venv → OK
- Smoke: `science-kit --help` lists init/conformance/run/verify/pack/
  paper/import-robin/problems; `import dirgha_science` OK
- Wheel: `dirgha_science-0.2.0.dev0-py3-none-any.whl`
  SHA256 `4dc19101f30d574c8eb816793d5607efdefe18fd11930809ec093f9e5bedc785`
- SBOM (pip freeze in clean venv): `science-kit @ file:///vercel/sandbox/repo`
  — zero runtime dependencies for the core package (extras: signing, quantum).

Test evidence accumulated:
- Local: 26 passed + 1 skipped (docker, no daemon)
- mlai cloud: 11/11 at P1 + packaging proof at 0.1.0
- dirgha-server: 25/25 incl. live Docker sandbox test (Docker 29.10.1)

Known cosmetic debt: package `__version__` aligned to 0.2.0.dev0 in source
after this wheel was built (rebuild before any public release).
Publishing remains Salik-gated; this file is evidence, not a release.
