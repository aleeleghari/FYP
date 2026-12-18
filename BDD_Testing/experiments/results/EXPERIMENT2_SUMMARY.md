# Experiment 2 - summary (2026-11-15)

No human annotators were available, so Experiment 2 was run with LLM agents,
in two rounds. Every agent saw only its packet (steps or definitions), never
the detector's code or output, and never another agent's answers.

## Design

| Part | Development round | Held-out test round |
|---|---|---|
| Real steps | 400 steps (same sample as the human study, `study/manifest.csv`) | 400 new steps, no location overlap (`study_llm_test/manifest.csv`, seed 20261115) |
| Annotators | A = Claude Opus, B = Claude Sonnet, independent and blind | new A (Opus) and B (Sonnet) agents |
| Adjudication | third blind Opus agent, 235 disagreements | new blind Opus agent, 230 disagreements |
| Planted benchmark | 244 cases (`seeded/cases.json`, SHA-256 887bdf15...) | 244 new cases (`seeded_test/cases.json`, SHA-256 bd3d5560...) |
| Benchmark author | blind agent, definitions only | new blind agent, definitions only |
| Rules | as of 2026-11-14 | fixed after the development round, then frozen (`rules_frozen_for_heldout.txt`, smell_analysis.py SHA-256 A46E976E...) |

Rules were changed only between the rounds, using development-round errors
(tests: `tests/test_dev_round_fixes.py`). Nothing was changed after the
held-out data was produced.

## Results

| Measure | Development round (old rules) | Held-out round (frozen new rules) |
|---|---|---|
| Annotator agreement, Cohen's kappa | 0.525 (moderate) | 0.555 (moderate) |
| Implementation agreement, kappa | 0.833 (140 steps) | 0.909 (85 steps) |
| Real steps, all - P / R / F1 | 0.510 / 0.679 / 0.583 | **0.755 / 0.659 / 0.704** |
| Real projects only - F1 | 0.502 | **0.699** |
| Steps with wording never seen while fixing - F1 | - | **0.719** (223 steps) |
| Planted benchmark - P / R / F1 | 0.570 / 0.774 / 0.656 | **0.725 / 0.883 / 0.796** |
| Planted smell detected | 106 / 136 (77.9%) | 121 / 136 (89.0%) |
| Clean steps flagged | 4 / 40 | 3 / 40 |
| Mapping accuracy vs annotators (Fast / Semantic / Deep) | 75.0 / 67.9 / 73.6% | 77.6 / 67.1 / 72.9% |

For reference only (not evidence - the fixes were designed on these data):
the new rules on the development data score F1 0.851 (real steps) and 0.833
(planted benchmark).

NFR-002 (smell F1 >= 0.80) is **not met**: 0.704 on held-out real steps and
0.796 on the held-out planted benchmark. NFR-001 (mapping accuracy >= 85%) is
not met against the annotators' choices (best: Fast 77.6%).

## Caveats

- Annotators are LLMs, not people; two different models from one vendor.
  Agreement is moderate, comparable to published human studies of smell
  labelling but not a substitute for them.
- Annotators see a step without the data table that follows it. 28 of the 35
  missed Unclear Assertions in the held-out round are two gauge-tests steps
  ("verify statistics in html with", "Statistics generated should have")
  whose expected values are in that table; the development-round labels had
  treated the same wording as clear. Excluding those 28 steps, held-out
  real-step F1 would be about 0.76 (sensitivity check only).
- Annotators disagreed between rounds on whether "Click <label>" is a UI
  dependency (23 of 45 held-out false positives), so per-type numbers for
  UI Element Dependency are unstable.
- 177 of the 400 held-out steps share their exact wording with a development
  step (Gauge suites repeat steps), hence the separate unseen-wording score.
- The planted benchmarks were written by an LLM from the definitions; the
  author's judgement defines the incidental smells (e.g. it rarely lists Long
  Step Name on long positives, which accounts for 14 held-out false positives).

## Files

- `results/llm_annotation/` - development round (old rules)
- `results/llm_annotation_dev_after_fixes/` - development data, new rules (reference only)
- `results/llm_annotation_heldout/` - held-out round
- `results/seeded_results.md`, `seeded_dev_after_fixes.md`, `seeded_heldout.md`
- Scripts: `annotation/llm_study.py`, `annotation/score_annotations.py --unseen-vs`, `seeded/run_seeded.py --cases --name`
