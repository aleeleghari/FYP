# Evaluation Results: Accuracy of the Smell Detector

## 1. How the tool was evaluated

No labelled dataset of smells in Gauge specifications exists, so we built our own reference answers ("ground truth") in two ways:

1. **AI reference (400 steps).** Two independent LLM annotators (Claude Opus and Claude Sonnet) labelled 400 randomly sampled held-out steps from real Gauge projects. Neither saw the tool's code or output, and a third, equally blind LLM settled their disagreements. This follows published practice for LLM-based annotation in software engineering (Ahmed et al., MSR 2025).
2. **Expert reference (75 steps).** A software engineering professor independently labelled 75 steps from the gauge-tests project, choosing from 25 smells that require human judgement. The professor did not see the tool's output. Following the recommended hybrid approach (Pangakis et al., 2023), this expert sample is used to validate both the tool and the AI reference.

The tool was then run on the same steps, and its findings were compared with each reference. All numbers below come from `experiments/live_demo.py`, which repeats the whole comparison in about 20 seconds. The reference files are protected by SHA-256 fingerprints recorded before the evaluation.

## 2. Results against the AI reference (400 held-out steps)

**Table A. Tool compared with the AI reference**

| Measure | All smell types | Without Hard-Coded Data* |
|---|---|---|
| Precision | 0.713 | 0.711 |
| Recall | 0.460 | 0.589 |
| **F1-score** | **0.559** (95% CI 0.48–0.62) | **0.644** (95% CI 0.57–0.70) |
| Steps where tool and reference give exactly the same answer | 266 / 400 (**66.5%**, 95% CI 61.7–70.9%) | 306 / 400 (**76.5%**, 95% CI 72.1–80.4%) |
| Clean steps that the tool correctly left clean | 217 / 240 (90.4%) | 256 / 282 (90.8%) |
| Cohen's kappa, tool vs reference | 0.554 (moderate) | — |
| Cohen's kappa, AI annotator A vs AI annotator B | 0.555 (moderate) | — |

\* Hard-Coded Data was redefined after the labelling: quoted values in Gauge steps are parameters, not hard-coded data. Results are therefore given both with and without this smell type.

**Reading:** about 7 in 10 of the tool's findings are confirmed by the reference, and the tool finds about half to 60% of the reference's smells. The tool agrees with the AI reference (κ = 0.554) about as well as the two AI annotators agree with each other (κ = 0.555). In other words, the tool is about as consistent with the reference as a second independent annotator would be.

## 3. Results against the expert (75 steps)

**Table B. Tool compared with the professor's answers**

| Measure | Value |
|---|---|
| Steps where tool and expert give exactly the same answer | **63 / 75 (84.0%**, 95% CI 74.1–90.6%) |
| Steps the expert judged clean that the tool also left clean | **62 / 63 (98.4%)** |
| Tool findings confirmed by the expert (precision) | 1 / 2 (0.50) |
| Expert's smells also found by the tool (recall) | 1 / 12 (0.08) |
| F1-score | 0.14 |
| Cohen's kappa | 0.141 (slight) |

**Reading:** the tool raises almost no false alarms. Of the 63 steps the expert judged clean, the tool flagged only one. However, it found only 1 of the 12 smells the expert reported. Those 12 were mostly judgement-based (Ambiguous Step, Hard-to-Understand, Verbose and Misleading Step Definitions), assigned to steps that contain no explicit signal such as a vague word or a chained "and". A rule-based detector cannot recognise such cases. The expert also judged two almost identical steps differently ("…and ensure failure" was marked as a smell, "…and ensure success" was not), which shows how subjective these smell types are.

## 4. Validating the AI reference against the expert

On the 19 steps that both the expert and the AI annotators labelled, the AI reference gave the **same answer as the expert on 17 (89.5%)**. The two differences were one Unclear Assertions marked by the AI but not by the expert, and one Hard-to-Understand Step marked by the expert but not by the AI. The sample is small, but this agreement supports using the AI reference for the larger 400-step evaluation.

## 5. Other accuracy results (from Chapter 5)

| Evaluation | Result |
|---|---|
| Seeded-smell benchmark (planted smells, held-out set) | F1 **0.795** |
| Step-to-code mapping vs annotators' chosen implementation (85 steps) | Fast 77.6%, Deep 72.9%, Semantic 67.1% (differences not significant) |
| Mapping agreement with Gauge's own step matching on real projects | **100%** (gauge-tests 981/981, python-selenium 18/18, java-maven 17/17) |
| Mapping on re-worded steps (78 steps) | Sentence-BERT **88.5%** top-1, TF-IDF 56.4% |
| Automated tests | 423 passing |

## 6. Summary

- **Precision is the tool's strength.** Against both references, most of what the tool reports is confirmed (about 0.71 against the AI reference), and it seldom flags clean steps (90% of AI-clean and 98% of expert-clean steps are left clean).
- **Recall is the main limitation**, especially for judgement-based smells that have no explicit wording signal (0.46–0.59 against the AI reference, 0.08 against the expert's 12 smells).
- The tool agrees with the AI reference as closely as two independent AI annotators agree with each other (κ 0.554 vs 0.555).
- The AI reference matched the expert on 17 of 19 shared steps.
- The F1 target of 0.80 (NFR-002) is not met on real steps (0.644). It is nearly met on the seeded benchmark (0.795).
- **Future work:** add a semantic or LLM-based layer for judgement-based smells, to raise recall while keeping the rules' precision and repeatability.

## 7. Threats to validity

- The AI reference was produced by LLMs from one vendor, and the adjudicator (Claude Opus) agreed with annotator A (also Claude Opus) in 212 of 225 disagreements.
- The expert sample is small (75 steps, one expert, one project) and contains only 12 smelly steps, so the expert precision and recall rest on very few cases.
- Judgement-based smells are subjective. Agreement between independent annotators was moderate (κ = 0.555), so no reference can be treated as exact truth.
- "Exact same answer" and per-decision accuracy are high partly because most steps are clean. Precision, recall, F1 and kappa are therefore reported as the main measures.
