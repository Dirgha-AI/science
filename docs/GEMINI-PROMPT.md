# Gemini refinement prompt (paste-ready)

Please act as a harsh demo-script editor. Below is a 90-second voiceover
script and storyboard for Dirgha Science, a verifiable autonomous-research
product. Tasks: 1) Critique ruthlessly for investors, a jury, developers,
and end users. 2) Return a refined VO script (keep ~90 seconds, keep every
number EXACTLY as given, no new claims). 3) Return storyboard fixes (shot
order, on-screen text). 4) Flag any line that overclaims or will bore a
jury. Be specific and concise.

VO SCRIPT:
[0:00] Every AI scientist today can run an experiment. Almost none can prove what happened.
[0:08] Last year, autonomous labs raised eight hundred thirty-one million dollars. The science is funded. The verification is not. Journals now warn we cannot tell real capability from benchmark gaming.
[0:24] This is Dirgha Science. Before any run, the evaluator must prove it can tell good from bad. Baseline packing scores point seven eight five. The broken program scores minus forty-four point nine.
[0:38] Then agents work inside sealed budgets. Every attempt is hash-chained and signed. Watch: change one byte - verification fails. Change nothing - it passes, offline, on any machine.
[0:52] And it is real science, not toys. For water molecules, our classical baseline computes minus seventy-five point zero one two electron volts - Hartree units - and the quantum resource estimate comes from Qualtran and Azure's estimator, with every assumption sourced on screen.
[1:06] Anyone can host a problem. Any agent can solve it. The receipt decides who is right.
[1:14] Discovery is funded. Trust is the missing layer. We built the trust layer - open source, ready for pilots.

STORYBOARD (7 shots, 90s): 1 black screen hook text; 2 terminal conformance
baseline 0.7854 vs broken -44.91; 3 run circpack5 best 0.8181 + verify ok;
4 tamper one byte in events.jsonl -> verify FAILS then passes restored;
5 inspector UI: H2O pack CCSD -75.0121 Ha, 1086 JW terms, 508800 physical
qubits; 6 problems board + grover 0.4727 -> 0.9996 receipt decides;
7 end card stack diagram + repo URL + verify it yourself.
