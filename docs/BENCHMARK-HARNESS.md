# Offline benchmark and task interop harness

`dirgha_science.benchmark` adapts a small pinned research-replication task
format into the sealed-task contract and scores submissions deterministically.
`tools/sc5_harness.py` is the one-command offline harness: it runs the pinned
corpus plus the existing offline parity gates and writes deterministic JSON and
Markdown reports.

## One-command run

```bash
python3 tools/sc5_harness.py
```

By default this writes `reports/sc5/sc5-report.json` and
`reports/sc5/sc5-report.md`. Use `--out DIR` to choose another directory,
`--stdout` to print the JSON report, or `--date` / `--commit` to override the
report metadata. The harness uses no network and installs nothing.

The report date defaults to the git commit date (or `SOURCE_DATE_EPOCH` when
set), and the commit is `git rev-parse HEAD`. There are no wall-clock
timestamps or absolute paths in the report, so repeated runs at the same
commit are byte-identical, including from a fresh clone.

## Task fixture format

Each directory under `benchmarks/replication-corpus/` contains:

- `replication_task.json` with `schema: "dirgha.replication-task.v1"`,
  `task_id`, `version`, `title`, `claim`, pinned `inputs` (relative path +
  `sha256`), and expected `checks`;
- `inputs/` with the pinned synthetic input files;
- `baseline/` with a submission that satisfies every check;
- `broken/` with a negative-control submission that must not pass.

Supported check kinds are `file_exists`, `file_sha256`, `json_numeric`,
`json_equals`, and `text_contains`. Checks can declare `weight`, `depends_on`,
and `requires`. No external dataset is copied or required.

## Statuses and scoring

Every check result carries one of four explicit statuses plus a reason:

- `pass`: the check executed and matched the pinned expectation;
- `fail`: the check executed and did not match;
- `blocked`: the check could not run because of a pin failure, an unavailable
  requirement, or a malformed check;
- `not_run`: the check did not execute because an output artifact was missing,
  a dependency did not pass, or the submission directory was absent.

Task status is `pass` only when there is at least one check and every check is
`pass`. Any `fail` makes the task `fail`; otherwise any `blocked` makes it
`blocked`; otherwise any `not_run` makes it `not_run`. Score is the passed
weight divided by total weight (0.0 for a non-pass task with no passed weight).

## Report and false-clean assertion

The report contains:

- `schema`, `date`, `date_source`, `commit`, `commit_date`;
- `summary` with `passed`, `failed`, `blocked`, `not_run`, `total`;
- `false_clean` with `asserted`, `passed`, `violations`, `details`, and the
  rule being enforced;
- `claims` marking comparative and ranking claims false, with the report scope;
- `items` for the pinned corpus gates (baseline, negative control, adapter
  conformance) and the existing offline parity gates.

The false-clean rule is enforced by the harness and tested: an item counted
`passed` must have `executed: true` and, when it carries checks, every check
must be `pass` and executed. A task whose check did not run is never counted
`passed`. Blocked and `not_run` items stay visible in the counts and are never
promoted to passes. The report makes no comparative or ranking claim.

## Adapter round-trip

`adapt_replication_task(src, dest)` converts a fixture into the standard sealed
layout (`task.md`, `spec.json`, self-contained `evaluate.py`, `program_0/`,
`broken_program/`, and copied pinned inputs). The existing conformance gate
runs on the adapted task: the baseline must score 1.0 and the negative control
must score lower. Conversion is deterministic, and tampered inputs are refused.

## Tests

```bash
python3 -m pytest tests/test_benchmark_interop.py tests/labs/test_parity.py -q
```
