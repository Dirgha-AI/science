# Using mlai cloud from OpenCode (max-use pattern)

OpenCode (this laptop, 8 GB) = coordinator/design/tiny edits.
mlai cloud = heavy compute (Medium now; **Large unlocks after free month**).
dirgha-server = sequential CI verification. Never bare `mlai` in C:\Users\ABC;
run from the project folder. Quote `#n` in PowerShell (`mlai cloud link "#1"`).

## Setup (done 5 Dec 2026)
- Project: `science-kit` (Medium profile), created + linked to this folder:
  `mlai cloud new -n science-kit --profile medium -y` (from science-kit dir)
- Cloud workspace: Linux sandbox, Python 3.11, 8 GB RAM, 4 cores.
- File transfer: `mlai sync link science-kit` then `mlai sync send` (laptop→cloud);
  `mlai sync bring` returns cloud changes. Conflicts never auto-overwrite.

## Execution patterns (pick by duration)
1. **Deterministic exec ≤90s:** `mlai cloud sh "<cmd>"` — probes, baseline runs, cat outputs.
2. **Long installs/builds:** background inside sh, then poll:
   `mlai cloud sh "nohup <cmd> > build.log 2>&1 & echo started"` →
   `mlai cloud sh "tail -5 build.log"` until done. Chunk pip installs per package.
3. **Agent tasks (long, multi-step):** `mlai cloud run "<task>" --mode auto` —
   user approved cloud-agent use on the infinite plan for scoped tasks.
   Follow with `mlai cloud status|watch|steer|stop`.
4. **Return code:** `mlai cloud patch` (inspect) → `mlai cloud pull` (git apply --3way locally).
   For data files: `mlai cloud sh "cat <file>"` and save locally.

## Hard rules
- NEVER `mlai cloud push` / `mlai cloud pr` (GitHub) without Salik per-instance approval.
  Default return path is patch/pull into the LOCAL git repo; commits stay local.
- Secrets: cloud commands do not inherit TOKEN/SECRET/API_KEY env (by design);
  pass explicitly only via MLAI_PASS_ENV when a scoped task truly needs one.
- Verify in cloud, record locally: run receipts/JSON land in science-runs + EVIDENCE.md;
  master session gets milestone notification with evidence paths (OpenCode lane duty).
- Costs: infinite plan this month per Salik; still scope tasks tightly, prefer $0
  deterministic sh commands over cloud-agent reasoning.

## Cheat sheet
```
mlai cloud doctor | projects | status
mlai cloud sh "<cmd>"                      # ≤90s deterministic exec
mlai cloud run "<task>" --mode auto        # long agent task
mlai cloud steer "<msg>" | stop | resume
mlai sync send | bring | now               # folder <-> cloud chat files
mlai cloud patch | pull                    # code return path
mlai cloud ls | cat <file> | diff          # browse cloud workspace
```
