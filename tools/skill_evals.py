"""Offline eval runner for the science skills.

A skill's claim is only as good as a case that fails without it. Every
``skills/<name>/eval/`` directory holds two files:

* ``cases.json`` -- inputs and the outcome each input must produce, plus a
  ``refuses`` substring for cases where the correct answer is a refusal.
* ``check.py`` -- the deterministic part of the skill's workflow, exposed as
  ``run(case_input) -> dict``. Where the engine already implements the step
  (retraction-aware ingest, bibliography identity) the checker calls the engine
  module instead of a copy, so drift in ``dirgha_science`` breaks the eval.

The runner needs no network and no model call: a case that cannot pass on this
machine did not pass at all.

    py tools/skill_evals.py --all
    py tools/skill_evals.py --skill literature-triage --json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
MISSING = object()


def skill_names() -> list[str]:
    """Every skill that ships an eval set, sorted."""
    if not SKILLS.is_dir():
        return []
    return sorted(
        path.name for path in SKILLS.iterdir() if (path / "eval" / "cases.json").is_file()
    )


def load_cases(skill: str) -> dict[str, Any]:
    return json.loads((SKILLS / skill / "eval" / "cases.json").read_text(encoding="utf-8"))


def _load_check(skill: str):
    path = SKILLS / skill / "eval" / "check.py"
    name = "skill_eval_" + skill.replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import checker at {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    if not callable(getattr(module, "run", None)):
        raise RuntimeError(f"{path} does not define run(case_input)")
    return module


def flatten(value: Any, prefix: str = "") -> dict[str, Any]:
    """Address nested results as dotted keys, lists as ``key[i]``."""
    flat: dict[str, Any] = {}
    if isinstance(value, dict):
        for key, item in value.items():
            flat.update(flatten(item, f"{prefix}.{key}" if prefix else str(key)))
    elif isinstance(value, list) and any(isinstance(item, (dict, list)) for item in value):
        for index, item in enumerate(value):
            flat.update(flatten(item, f"{prefix}[{index}]"))
    else:
        flat[prefix] = value
    return flat


def run_case(module, case: dict[str, Any]) -> list[str]:
    """Failures for one case; empty means the case passed."""
    refuses = case.get("refuses")
    try:
        result = module.run(case.get("input", {}))
    except ValueError as exc:
        if refuses is None:
            return [f"raised ValueError: {exc}"]
        return [] if refuses in str(exc) else [f"refused with {str(exc)!r}, expected {refuses!r}"]
    if refuses is not None:
        return [f"expected a refusal containing {refuses!r}, got {result!r}"]
    flat = flatten(result)
    failures: list[str] = []
    for key, expected in flatten(case.get("expect", {})).items():
        actual = flat.get(key, MISSING)
        if actual is MISSING:
            failures.append(f"{key}: missing (returned keys: {sorted(flat)})")
        elif actual != expected:
            failures.append(f"{key}: expected {expected!r}, got {actual!r}")
    return failures


def run_skill(skill: str) -> dict[str, Any]:
    """Run every case in one skill's eval set."""
    spec = load_cases(skill)
    module = _load_check(skill)
    cases = []
    for case in spec.get("cases", []):
        failures = run_case(module, case)
        cases.append({"id": case.get("id", "?"), "ok": not failures, "failures": failures})
    return {
        "skill": skill,
        "cases": cases,
        "ok": bool(cases) and all(case["ok"] for case in cases),
    }


def run_all(only: str | None = None) -> list[dict[str, Any]]:
    names = [only] if only else skill_names()
    if only and only not in skill_names():
        raise SystemExit(f"unknown skill {only!r} (have: {', '.join(skill_names()) or 'none'})")
    return [run_skill(name) for name in names]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="skill_evals", description=__doc__.splitlines()[0])
    parser.add_argument("--skill", default=None, help="run one skill's eval set")
    parser.add_argument("--all", action="store_true", help="run every eval set (default)")
    parser.add_argument("--json", action="store_true", help="machine-readable summary")
    args = parser.parse_args(argv)

    results = run_all(args.skill)
    if args.json:
        print(json.dumps({"results": results, "ok": all(r["ok"] for r in results)}, indent=2))
    else:
        for result in results:
            for case in result["cases"]:
                line = f"{'PASS' if case['ok'] else 'FAIL'} {result['skill']}/{case['id']}"
                print(line if case["ok"] else line + "\n  " + "\n  ".join(case["failures"]))
            passed = sum(1 for case in result["cases"] if case["ok"])
            print(f"{result['skill']}: {passed}/{len(result['cases'])} cases")
    return 0 if all(result["ok"] for result in results) else 1


if __name__ == "__main__":
    sys.exit(main())
