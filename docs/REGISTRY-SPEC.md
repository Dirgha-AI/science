# Problem registry spec (M5 draft)

A problem pack = one record in `problems.json` + its task directory.

Record fields: id, title, domain, task_dir (repo-relative path or hosted
URL), metric, direction, status (seeded|open|solved|archived), source
(local|learntosolve|community:<host>), reward, evidence_ref,
signature + scheme (ed25519-v1, over canonical record minus signature).

Rules:
1. Signed packs only on the public board: `science problems sign <id>`
   with the publisher Ed25519 key; verifiers run `verify_record`.
   Unsigned = seeded/local only, never listed as open community problems.
2. Hosting: anyone hosts packs (git repo, tarball, URL). Dirgha keeps no
   custody; the registry record points at the host. Discovery = git
   search + board mirrors, not a central server (federation, M6).
3. Solved requires evidence_ref pointing at a sealed run under
   science-runs/ whose receipt verifies (chain + signature if present).
4. Evaluator in every pack must pass conformance (baseline scores,
   broken_program fails) before status can leave `seeded`.
5. Versioning: record `version` bumps on task_dir content change;
   signature must be refreshed (signature covers the whole record).
