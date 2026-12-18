# Evaluation experiments

Reportable evidence for the thesis. The built-in `evaluation.py` sets are tiny
smoke tests (4 mappings, 2 smells) — **do not quote them as results**. Use these.

| Experiment | Question it answers | Who does the work |
|---|---|---|
| `paraphrase/` | When a step is worded differently from its code, which method still finds the code? Is NLP better than string matching? | Automatic — **but the team must review the AI-drafted rewordings first** |
| `annotation/` (LLM study, done) | How precise and complete is the tool against independent judgement? Do two annotators agree (Cohen's kappa)? | Automatic: two blind LLM annotators + a blind LLM adjudicator, development round and held-out round (section 2) |
| `seeded/`, `seeded_test/` (done) | Does the tool find smells that are known to be there, and stay quiet on clean steps? | Automatic: benchmark written from the definitions by a blind LLM author (section 3) |
| `annotation/study/` (human study, optional) | The same as the LLM study, with people | Two people label 400 steps; the workbooks are still blank |

Results land in `experiments/results/`.

---

## 1. Paraphrase-robustness benchmark

```powershell
python experiments\paraphrase\run_paraphrase.py            # ~1 min
python experiments\paraphrase\run_paraphrase.py --no-sbert # without Sentence-BERT
```

* **Data:** `paraphrase/paraphrases.json` — the project's 26 implementations
  (18 `@step` functions + 8 Gauge concepts; the same set exists in
  `real_projects/python-selenium-master`), each reworded at three difficulty
  levels (light / moderate / heavy), plus the original wording (sanity check)
  and 20 steps that have no implementation. 124 cases.
* **Methods:** exact Gauge step match · edit distance · TF-IDF (tool's Fast
  mode) · word embeddings · combined (tool's Semantic mode) · Sentence-BERT
  (tool's Deep mode; needs `requirements-experiments.txt`).
* **Metrics:** top-1 accuracy and MRR per level with 95% bootstrap CIs;
  orphan-separation AUC; end-to-end accuracy with the threshold chosen by
  2-fold cross-validation (folds split by implementation, so a threshold never
  sees the steps it is tested on). Deterministic: fixed seed.

### Provenance and check of the benchmark
The rewordings were drafted with an AI assistant. Every case was then checked
(also by the AI assistant, not by an independent human) for two things: that
each `light` / `moderate` / `heavy` rewording **means the same as its target**,
and that `accept` lists every equivalent implementation (e.g. both "Log out"
and "Log out the customer"). No case needed changing, so the numbers below
stand. The thesis (Sections 5.2.4 and 5.4.4) states this provenance. The
`"reviewed"` flag in `paraphrases.json` is left `false`: it is reserved for a
human review. To strengthen the benchmark, add 1–2 rewordings per target
written by a person, set `"reviewed": true` and re-run the script.

### Results (AI-drafted, AI-checked)

| Method | Top-1, reworded steps (95% CI) | Orphan AUC | Accuracy, CV threshold |
|---|---|---|---|
| Exact step match | 1.3% (0–3.8) | 0.506 | 20.4% |
| Edit distance | 66.7% (56.4–76.9) | 0.750 | 63.3% |
| TF-IDF (Fast) | 56.4% (46.2–67.9) | 0.831 | 59.2% |
| Word embeddings | 60.3% (50.0–70.5) | 0.798 | 55.1% |
| Combined (Semantic) | 59.0% (48.7–69.2) | 0.874 | 60.2% |
| **Sentence-BERT (Deep)** | **88.5% (80.8–94.9)** | **0.921** | **79.6%** |

Reading: plain string matching cannot follow rewording at all, so NLP is
required. The classic NLP modes are good at separating real matches from
orphans (AUC 0.83–0.87) but only on par with edit distance at *choosing* the
right implementation; Sentence-BERT is clearly best on both. This finding is
why the dashboard now offers a **Deep** mode. Its default threshold (0.40) is
the mean of the two cross-validated thresholds (0.43 / 0.38); the same procedure
confirmed 0.50 for the Semantic mode (0.48 / 0.49).

---

## 2. Experiment 2 with LLM annotators (done, 2026-11-15)

No human annotators were available, so the study was run with LLM agents.
Full design, numbers and caveats: `results/EXPERIMENT2_SUMMARY.md`.

* **Annotators:** two independent agents on different models (Claude Opus,
  Claude Sonnet). Each read only `guide_*.md`, `definitions.md` and
  `steps.csv` - never the detector's code or output, never the other's labels.
* **Adjudicator:** a third, equally blind agent decided every disagreement;
  annotator answers were shown in random order.
* **Two rounds.** The *development round* (`annotation/study_llm/`, the 400
  steps of the human sample) scored the 2026-11-14 rules. Rules were then fixed
  using only its errors (`tests/test_dev_round_fixes.py`) and frozen
  (`results/rules_frozen_for_heldout.txt`). The *held-out round*
  (`annotation/study_llm_test/`, 400 new steps, no overlap) was labelled by new
  agents and scored once. Steps whose exact wording also appeared in the
  development sample are reported separately (`--unseen-vs`).

```powershell
python experiments\annotation\llm_study.py --study experiments\annotation\study_llm_test packet
#   ... annotator agents write labels_A.csv / labels_B.csv ...
python experiments\annotation\llm_study.py --study experiments\annotation\study_llm_test fill
python experiments\annotation\score_annotations.py --study experiments\annotation\study_llm_test --out experiments\results\llm_annotation_heldout --no-tool
python experiments\annotation\llm_study.py --study experiments\annotation\study_llm_test adjpacket
#   ... adjudicator agent writes adjudication_decisions.csv ...
python experiments\annotation\llm_study.py --study experiments\annotation\study_llm_test adjudicate
python experiments\annotation\score_annotations.py --study experiments\annotation\study_llm_test --out experiments\results\llm_annotation_heldout --unseen-vs experiments\annotation\study\manifest.csv
```

| | Development round (old rules) | Held-out round (frozen rules) |
|---|---|---|
| Annotator kappa | 0.525 | 0.555 |
| Real steps P / R / F1 | 0.510 / 0.679 / 0.583 | 0.755 / 0.659 / **0.704** |
| Real projects only F1 | 0.502 | 0.699 |
| Unseen wording F1 | - | 0.719 |
| Mapping vs annotators (Fast / Semantic / Deep) | 75.0 / 67.9 / 73.6% | 77.6 / 67.1 / 72.9% |

The annotators are LLMs, not people: report them as such.

## 3. Seeded-smell benchmark (done)

```powershell
python experiments\seeded\run_seeded.py                                                  # development benchmark
python experiments\seeded\run_seeded.py --cases experiments\seeded_test\cases.json --name seeded_heldout
```

244 one-step cases per benchmark (4 positives and 2 near-misses for each of
the 34 codes, 40 clean steps), written from `definitions.md` alone by an agent
that never saw the detector (`brief.md`). The file's SHA-256 is stored next to
it and in the results, so it cannot be edited after scoring. Held-out
benchmark: P 0.725 / R 0.883 / **F1 0.796**, 121 of 136 planted smells found,
3 of 40 clean steps flagged (development benchmark with the old rules: F1 0.656).

## 4. Human two-annotator study (optional)

```powershell
python experiments\annotation\sample_steps.py      # creates the study (once)
#   ... two people label annotation_A.xlsx and annotation_B.xlsx separately ...
python experiments\annotation\score_annotations.py # agreement + adjudication sheet
#   ... resolve disagreements together in adjudication.xlsx ...
python experiments\annotation\score_annotations.py # final results
```

* **Sample:** 400 steps from this project and the four real repositories in
  `../real_projects/`, spread evenly across projects, random with a fixed seed.
  Already generated in `annotation/study/` — do not regenerate once labelling
  has started (the script refuses unless you pass `--force`).
* **Blind:** the workbooks show only the steps, never the tool's findings.
* **Scope:** the 34 smell types a person can judge from one step
  (`annotation/common.py`, codes S01–S34). Scenario-, table-, file- and
  cross-file smells need more context and are out of scope; since the 2026-11
  redesign this includes *Steps with Missing Assertions*, which now depends on
  the steps after the action.
* **Same steps as the LLM development round.** The rules were tuned on that
  round's errors (2026-11-15), so a human study on these 400 steps is a
  development-set measurement for the current rules; for a fair human score,
  label the held-out sample instead (`sample_steps.py --exclude
  annotation/study/manifest.csv --seed 20261115 --out <folder>` reproduces it).
  Do not change detection rules between labelling and scoring.
* **Output:** Cohen's kappa per smell type and overall (with the Landis & Koch
  label), kappa for the implementation choice, then the tool's precision /
  recall / F1 per type (micro + macro) — once over all projects and once over
  the real projects only (the fixture corpus was written to contain smells) —
  and mapping accuracy for each available mode.
* Results stay **provisional** until every disagreement is resolved; until
  then only items both annotators agreed on count.

### Labelling instructions (also inside each workbook)
1. Work alone; do not compare until both are finished.
2. Column **Smell codes**: every smell code you see (`S03; S12`), or `none`.
3. Column **Correct implementation** (Python projects only): pick from the
   drop-down, or `(no implementation)`.
4. Budget about 2 hours each for 400 steps.

Typical kappa targets: ≥ 0.61 "substantial", ≥ 0.81 "almost perfect". Types
with low kappa are themselves a finding: the smell's definition is subjective.
