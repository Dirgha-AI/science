# Interop proof — Sakana Agentic Scientist v3 circpack (5 Dec 2026)

Real third-party task (github.com/SakanaAI/AI-Scientist-v3, examples/circpack),
sparse-cloned and imported unmodified by `science_kit.interop.import_sakana_task`.

## What their task actually looks like
- `task.md` (goal: maximize sum of radii, n=26, unit square)
- `evaluate.py` — argparse CLI (`--program_path`, `--results_dir`), loads a
  `solution()` function via importlib in a child process with timeout,
  validates packing, writes `metrics.json` (`combined_score`) + `correct.json`.
  Imports sibling `capture.py` (OutputCapture).
- `program_0/program_spec.toml` (`code_root="src"`, entrypoint `program.py`)
  + `program_0/src/program.py` defining `solution() -> (centers, radii, sum)`.

## Adapter mapping (interop.py v2)
- Entrypoint resolved from program_spec.toml → `src/program.py`.
- Original evaluator + sibling modules vendored verbatim under `_sakana/`.
- Generated shim `evaluate.py` (our sealed contract): calls vendored
  `main(entry, tmpdir)`, maps metrics+correct to `{"score": ...}` JSON,
  exit 0 iff correct.
- Baseline copied recursively to `program_0/`; `broken_program/` generated
  with `solution()` raising (negative control).
- Provenance recorded in spec.json `imported_from` (format, source, entrypoint).

## Result (mlai cloud sandbox, .venv python3.11 + numpy)
```
conformance_passed: true
baseline_score: 0.9597642169962064   (sum of radii, Sakana baseline construction)
baseline_exit: 0
```
Broken program fails conformance as designed. Local suite: 19/19 incl.
synthetic Sakana-shape import test.

## Known limits
- Loop solving of imported Sakana tasks uses the generic `command` worker
  (their investigation loop format is richer; we do not fork it).
- Vendored evaluator is executed as-is: trusted-task assumption remains
  until the M2 sandbox runner lands.
- Robin CSV ingest / full Metriq schema parity: documented subset only.
