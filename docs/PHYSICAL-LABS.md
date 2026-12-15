# Physical lab-loop codebases: verified survey (2026-12-15)

GitHub-verified (licence/stars/push date from the API today) open-source
codebases that actually close a physical lab loop — plan, execute on
hardware, measure, learn. Judged for Labs integration: adopt (dependency),
adapt (pattern/interface), or external-only.

| Repo | Licence | Stars | Last push | Loop role | Verdict for Labs |
|---|---|---:|---|---|---|
| `PyLabRobot/pylabrobot` | MIT | 684 | 2026-12-14 | Hardware-agnostic liquid-handling SDK: `LiquidHandler(backend, deck)`, typed resources (Deck/Plate/Well), layouts separate from protocols | **ADAPT now** (adapter shape behind campaign Instrument), adopt backend when hardware exists |
| `Opentrons/opentrons` | Apache-2.0 | 544 | 2026-12-15 | Protocol engine + robot server for Flex/OT-2; declarative labware/instrument loading | **ADAPT patterns** (protocol metadata/requirements); adopt only as Flex/OT-2 backend |
| `Noel-Research-Group/Robochem_Flex` | Apache-2.0 | 56 | 2026-09-25 | Low-cost modular self-driving chemistry platform (open hardware + code) | **ADAPT** as reference physical build; candidate partner-lab hardware |
| `the-matter-lab/atlas` | MIT | 57 | 2025-05-21 | Planner "brain" for self-driving labs (GP Bayesian optimization, ask-tell seam) | **ADAPT** as sidecar planner upstream of JobSpec generation (py-version/heavy-dep caveats recorded earlier) |
| `the-matter-lab/olympus` | MIT | 110 | 2024-11-24 | Benchmarking framework for experiment planning/optimization strategies | **ADOPT patterns** for planner evaluation; good testbed for tree-search scorers |
| `AD-SDL/wei` | MIT | 9 | 2025-05-02 | Workcell Execution Interface: YAML flowdefs (module/action/args), module-aware scheduling | **ADOPT pilot patterns** — flowdef ≈ JobSpec; closest execution-layer match |
| `AccelerationConsortium/sila2-connectors` | none reported | 7 | 2026-12-01 | SiLA2 instrument connectors for self-driving labs | **WATCH** — licence unclear on GitHub; SiLA2 is the interoperability standard to speak regardless |
| `the-matter-lab/ChemOS` | NOASSERTION | 66 | 2022-06-22 | Materials acceleration platform (orchestrates planner+lab) | **Skip** — stale (2022), licence unreported; Olympus/Atlas supersede it |

## How they compose (the physical stack Science/Labs plugs into)

```
Plan     Atlas / Olympus planners        -> campaign proposer (labs/campaign.py)
Execute  Wei flowdefs / PyLabRobot / Opentrons protocols / SiLA2 connectors
Measure  instrument backends -> Measurement records (sample, value, raw hash)
Learn    campaign controller updates best-so-far; receipts seal every step
```

Labs already owns the middle contract (`JobSpec`/`JobResult`, placement
policy, hash-chained campaign steps). Physical integration = an
**Instrument adapter** implementing the campaign `Instrument` callable over
PyLabRobot (or Wei) — no Labs core changes needed. That adapter is the
next build item when hardware or a partner lab exists; until then the
fake-instrument tests are the executable specification.

## Excluded after checking

- Search-noise repos (awesome lists, student projects, 0-2 star forks):
  not maintenance-grade foundations.
- nnU-Net/MONAI: imaging models, not lab-loop execution (already in
  `docs/ALTERNATIVES.md`).
