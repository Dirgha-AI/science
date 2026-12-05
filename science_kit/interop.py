"""Interop adapters (M3): import external task formats into science-kit contracts.

Sakana Agentic Scientist v3 tasks ship a task dir (task.md + evaluator +
baseline program). This adapter maps such a dir onto our contract:
task.md → task.md, evaluator script → sealed evaluate.py, baseline
program → program_0/main.py, plus a generated broken_program negative
control (exits nonzero) and spec.json. Provenance recorded in spec.json
under `imported_from` — approximately is not silently presented as exact.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path


def _find_baseline(src: Path) -> Path:
    for cand in (src / "program_0", src / "baseline", src / "program"):
        if cand.is_dir():
            return cand
    raise FileNotFoundError(f"no baseline program dir (program_0/baseline/program) in {src}")


def _find_evaluator(src: Path) -> Path:
    for name in ("evaluate.py", "evaluator.py", "eval.py"):
        if (src / name).is_file():
            return src / name
    raise FileNotFoundError(f"no evaluator script (evaluate.py) in {src}")


def _program_entry(program_dir: Path) -> Path:
    for name in ("main.py", "program.py", "train.py"):
        if (program_dir / name).is_file():
            return program_dir / name
    raise FileNotFoundError(f"no main.py/program.py/train.py in {program_dir}")


def import_sakana_task(src_dir: str | Path, dest_dir: str | Path,
                       metric: str = "score", direction: str = "maximize") -> Path:
    src, dest = Path(src_dir), Path(dest_dir)
    if dest.exists():
        raise FileExistsError(f"destination exists: {dest}")
    baseline = _find_baseline(src)
    entry = _program_entry(baseline)
    evaluator = _find_evaluator(src)

    (dest / "program_0").mkdir(parents=True)
    (dest / "broken_program").mkdir(parents=True)
    if (src / "task.md").is_file():
        shutil.copyfile(src / "task.md", dest / "task.md")
    else:
        (dest / "task.md").write_text(
            f"# {src.name}\n\nImported from Sakana-style task at {src} (no task.md upstream).\n",
            encoding="utf-8")
    shutil.copyfile(evaluator, dest / "evaluate.py")
    for item in baseline.iterdir():
        if item.is_file():
            shutil.copyfile(item, dest / "program_0" / item.name)
    # Negative control: copy baseline, entry point replaced by immediate failure.
    for item in baseline.iterdir():
        if item.is_file() and item.name != entry.name:
            shutil.copyfile(item, dest / "broken_program" / item.name)
    (dest / "broken_program" / entry.name).write_text(
        "import sys\nsys.exit(3)  # generated negative control (interop adapter)\n",
        encoding="utf-8")
    spec = {
        "task_id": dest.name,
        "version": "0.1.0",
        "metric": metric,
        "direction": direction,
        "budgets": {"tokens": 0, "usd": 0.0, "wallclock_s": 600},
        "seeds": [1],
        "policy_ref": None,
        "imported_from": {"format": "sakana-agentic-scientist-v3-style", "source": str(src)},
    }
    (dest / "spec.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    return dest
