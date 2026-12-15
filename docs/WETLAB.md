# The wet-lab loop: what's possible today, where it's headed (2026-12-15)

Verified against primary/public sources today. This is the physical end of
the Labs campaign loop: your own body type, genes, organs and cells as the
experiment substrate — with honest limits.

## The three loops that already exist

1. **Design loop (in silico — Labs lives here today).** Sequencing and
   literature go in; candidate designs come out, verifiable offline.
   Proof: PopVax's open Yash project iterated four mRNA vaccine designs
   (tumour-only → paired tumour/normal → +plasma VUS → +community audit
   gates) and closed contributions in Dec 2026 moving to manufacturing.
   BioNTech's platform compares tumour vs healthy exomes to select up
   to 34 patient-specific neoantigens per vaccine (intismeran autogene;
   pancreatic Phase 2 IMcode003 ongoing with Roche — while its colorectal
   Phase 2 monotherapy trial was halted Aug 2026: personalization is not
   automatic success).
2. **Cloud-lab execution loop (physical, rented).** Ginkgo Cloud Lab
   (launched 2026) runs protocols on Nebula: 103 robotic cells on a
   magnetic rail in Boston, programmed via browser/API. In Feb 2026 an
   OpenAI GPT-5-driven autonomous lab beat the state-of-the-art
   scientific benchmark by 40% on cell-free protein synthesis cost.
   Robots execute; AI proposes and learns. This is the execution tier
   our `cloudlab.py` adapter targets.
3. **Per-patient manufacturing loop (regulated, centralized).** Autologous
   CAR-T: your cells out → engineered → back, constrained by vein-to-vein
   time; closed-system automation is shortening timelines. Personalized
   mRNA vaccines follow the same physical pattern (biopsy/blood →
   foundry manufacture → clinic). No home manufacturing: GMP, safety and
   regulation keep this in foundries/clinical infrastructure.

## Specificity: possible today / headed / not yet

| Horizon | What | Status |
|---|---|---|
| **Today** | Literature + variant evidence synthesis per person (whole-corpus, verifier-gated) | DONE in Labs (PCOS 1.52M tokens; Yash pilot pattern) |
| **Today** | Open design iteration with community review (PopVax model) | DONE as pattern; showcase implemented |
| **Today** | Rent cloud-lab execution (assays, protein expression) via API | EXISTS (Ginkgo Nebula et al.); Labs adapter interface built, transport credential-gated |
| **Today** | Simulated workcell physics (MuJoCo twin, sealed scoring) | DONE (lab-simulation pack + MuJoCo rollout rendered) |
| **1–3 years** | Closed sim→cloud-lab→measure→learn campaigns for assays/materials | Campaign controller done offline; physical adapter is the remaining build |
| **1–3 years** | Shorter vein-to-vein personalized manufacture (closed systems) | Industry direction; Science role = design/provenance/receipts |
| **Not yet** | Autonomous personal wet lab at home making your medicine | Not possible safely/legally today; do not claim |

## Where Science/Labs sits

Science owns the trust spine of the wet loop — sealed evaluators score the
design before manufacture, campaign steps are hash-chained, measurements
ingest with custody hashes (`labs/cloudlab.py`), and a signed receipt binds
proposal → execution → measurement → report. Labs never manufactures;
foundries/cloud labs execute under the same JobSpec contract when plugged
in. That separation is the product: anyone's wet lab, verified the same way.
