# Defending the evaluation: LLM labels, human labels and the live demo

Prepared for the final evaluation. Every claim below is checked against the source; page numbers refer to the PDF.

---

## Q1. "Why did you use an LLM, not human judgement, to measure precision and recall?"

### First, a correction: PyNose did NOT use an LLM

PyNose (Wang et al., ASE 2021, arXiv 2108.04639) evaluated its tool with **human labels only**:

> "We randomly selected eight projects ... This process resulted in a total of 37 annotated files ... three authors of the paper individually did the labelling and discussed their results afterwards to reach a consensus." (Section IV-B, p. 7)

The tool was then compared with that human oracle (P 94.0%, R 95.8%, F1 94.9%, Table IV). PyNose came out in August 2021, before ChatGPT (November 2022). **Do not say PyNose used an LLM.** An examiner who knows the paper would catch it at once.

PyNose is still useful to you, in two ways:
1. **"No dataset existed, so we built our own."** PyNose says: "As there are no existing datasets containing information for all the supported smells, we decided to construct our own validation set." (p. 7) That's your situation too: no labelled set of BDD/Gauge smells exists.
2. **The tool's own authors were the annotators.** PyNose's three labellers were the paper's authors, and the set was small (37 files). So your team labelling a sample yourselves is accepted practice, as long as you label independently and then resolve disagreements together, exactly as PyNose did.

### Published work that uses LLMs as annotators or judges

| Work | What it shows | How to use it |
|---|---|---|
| Ahmed, Devanbu, Treude, Pradel, **"Can LLMs Replace Manual Annotation of Software Engineering Artifacts?"**, MSR 2025 (arXiv 2408.05534) | 6 LLMs on 10 annotation tasks from earlier SE studies. On some tasks, human-LLM agreement is close to human-human agreement (e.g. 0.49 vs 0.52). On others, such as causality, it isn't (0.22 vs 0.44). **Model-model agreement predicts whether an LLM is suitable** (Spearman 0.65). | Closest match to your design. You measured agreement between two LLMs (κ = 0.555), which is the signal they recommend checking. It's moderate, not high, and they also say LLMs replace *part* of human effort, not all of it. That's why you added human labels. |
| Wang et al., **"Can LLMs Replace Human Evaluators? An Empirical Study of LLM-as-a-Judge in Software Engineering"**, ISSTA 2025 (arXiv 2502.06193) | LLM judges are close to human scores on some SE tasks (code translation, code generation) but not all. | LLM judgement is an established, peer-reviewed evaluation method in SE, and its reliability depends on the task. |
| Gilardi, Alizadeh, Kubli, **"ChatGPT outperforms crowd workers for text-annotation tasks"**, PNAS 120(30), 2023 | Zero-shot ChatGPT beat crowd workers on most annotation tasks, and its agreement between runs was higher than that of trained annotators. | Shows that LLM labelling is accepted in a top general-science journal. |
| Zheng et al., **"Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena"**, NeurIPS 2023 | A GPT-4 judge agreed with human preferences over 80% of the time, about the same as humans agree with each other. | The original "LLM-as-a-judge" paper. |
| Baltes, Wagner et al., **"Guidelines for Empirical Studies in Software Engineering involving LLMs"** (arXiv 2508.15503, llm-guidelines.org) | Lists "LLMs as annotators" as a recognised study type. Says LLM output should be validated with humans when quality matters and no reference data exists. Says hybrid human-LLM annotation can raise accuracy. | Shows the SE community's own rules allow LLM annotators, and that your human validation step is what those rules ask for. |

### Suggested answer (about 30 seconds)

"No labelled dataset of Gauge smells exists, so we had to build a reference. We used two independent LLM annotators from different models. Neither saw our tool's code or output, and a third, equally blind model settled their disagreements. This follows published SE practice: Ahmed et al. at MSR 2025 showed LLMs can replace part of human annotation, and the field's LLM guidelines recognise LLMs as annotators. We report the LLM agreement (κ = 0.555) openly. We also checked a sample against people, because the same guidelines say LLM labels should be validated by humans."

### Weaknesses to admit before they're raised

- **The adjudicator almost always sided with annotator A.** In 212 of the 225 smell disagreements, the adjudicator (Claude Opus) chose the answer of annotator A, which was also Claude Opus. It chose B 9 times and neither 4 times. So the LLM reference is very close to *one* model's opinion. The human sample is your answer to this.
- All three LLMs come from one vendor.
- No published smell detector we found was scored *only* against LLM labels. The accepted pattern is LLM labels **plus** a human-validated subset (Pangakis et al.; Baltes et al.). That's why the human study matters.

---

## Q2. "You use both LLM and human labels. Has anyone done that, and how did they justify it?"

Yes. It's the recommended pattern, usually called **human validation of LLM annotation** or **hybrid human-LLM annotation**:

| Work | Design | Their justification |
|---|---|---|
| Pangakis, Wolken, Fasching, **"Automated Annotation with Generative AI Requires Validation"** (arXiv 2306.00176, 2023) | The LLM labels everything. A subset labelled by experts is used to check whether the LLM labels can be trusted for that task. | LLM quality "depends heavily on the dataset and the annotation task", so it must be checked against humans *for each task*. |
| Pangakis & Wolken, **"Keeping Humans in the Loop: Human-Centered Automated Annotation with Generative AI"** (ICWSM 2025) | The same workflow, applied to more tasks | LLM labels often differ from human judgement even after prompt tuning, so the human validation set is essential. |
| Wang et al., **"Human-LLM Collaborative Annotation Through Effective Verification of LLM Labels"**, CHI 2024 (DOI 10.1145/3613904.3641960) | The LLM labels and explains each label. A verifier scores how reliable each label is, and people re-label the least reliable ones. | Combines the scale of LLMs with the accuracy of human review. |
| Ahmed et al., MSR 2025 (above) | Hand part of one human annotator's work to an LLM and measure whether agreement changes. | Delegating 50% of one annotator's work to an LLM (chosen by model confidence) didn't change agreement significantly on one task. They call this a first step towards mixed human-LLM evaluations. |
| Baltes, Wagner et al., guidelines (above) | Hybrid human-LLM annotation | Hybrid annotation "may further increase accuracy and allow for the correction of incorrectly applied labels". |
| ML job-postings study (arXiv 2611.18915) | Two human coders plus an LLM-as-a-judge as a third annotator, with pairwise Cohen's κ for each pair | They report each pair separately because the annotators "are not interchangeable". This is the same layout as your agreement table. |

### Suggested answer

"We follow the validation workflow from Pangakis et al. and from the SE LLM guidelines. The LLMs label the full 400 held-out steps, which gives us scale. Two of us independently labelled a random sample of the same steps and then resolved disagreements together, as PyNose's authors did. We then report three things: agreement between the two people, agreement between the people and the LLM reference, and the tool's scores against each. If the tool scores about the same against both, the LLM numbers are trustworthy. If not, the human numbers are the ones to believe."

### How to run the human study tonight

1. `python experiments/live_demo.py human-packet -n 100` creates `experiments/annotation/study_human/annotation_A.xlsx` and `annotation_B.xlsx`. Each holds 100 steps drawn at random, per repo, from the **same held-out 400 steps** the LLMs labelled. They contain no LLM labels and no tool output.
   - Do **not** use the old blank workbooks in `experiments/annotation/study/`. Those are the development-round steps, and the rules were tuned on them, so they would flatter the tool.
   - If 100 is too many tonight, `-n 60` still gives a usable sample. Smaller samples mean wider confidence intervals, so say so.
2. Each person fills in **their own** workbook alone: smell codes, or `none`, for every step. Don't discuss steps until both are finished. The "Correct implementation" column is optional.
3. `python experiments/annotation/score_annotations.py --study experiments/annotation/study_human --out experiments/results/human_annotation` reports your agreement and writes `study_human/adjudication.xlsx` listing your disagreements. Resolve them **together**: fill in "Final codes", then run the command again.
4. `python experiments/live_demo.py freeze` records the fingerprints. Then commit `study_human/` and `results/reference_fingerprints.json`, so git dates the labels before the evaluation.
5. Report honestly: the people who labelled are the tool's authors (as in PyNose), and the workbook definitions are the *current* ones, so the Hard-Coded Data redefinition doesn't affect the human numbers.

---

## Q3. "Show me the results now." The live demo

`experiments/live_demo.py` runs the detector **at that moment** on the real spec files and scores it against the stored labels. Nothing is read from old result files.

Open a terminal in the `BDD_Testing` folder. Use the project's Python (`.venv313\Scripts\python.exe` on the laptop).

| Say | Run | What the examiner sees | Time |
|---|---|---|---|
| "These are our results, computed now." | `python experiments\live_demo.py` | The tool runs on 400 held-out steps in 83 spec files. Shows precision / recall / F1 against the LLM reference (0.713 / 0.460 / **0.559**, and **0.644** without Hard-Coded Data, the report's Table 5.19), against the human reference once it exists, and a κ table (LLM vs LLM 0.555, tool vs LLM 0.554, human vs human, human vs LLM). | about 15 s |
| "The labels weren't changed after the fact." | (shown at the top of the same output) | The SHA-256 of every label file, marked *unchanged* since `freeze`, plus the tool's git commit | — |
| "Pick any steps; judge them yourself." | `python experiments\live_demo.py spot -n 5` | Shows random steps. The examiner presses Enter to see the tool's answer next to the LLM and human answers, then says whether the tool is right. A tally is shown at the end. The seed is printed, so the same steps can be shown again. | 2-3 min |
| "Label them before you see our answers." | `python experiments\live_demo.py spot -n 5 --blind` | The examiner types their own smell codes first. Then the script shows how often they matched the tool, the LLM reference and the human reference. | 3-5 min |
| "Why did it flag this one?" | `python experiments\live_demo.py show T0021` | One step: tool, LLM A, LLM B, adjudicator (with its reason), humans, plus the word the tool matched and its suggested fix | 10 s |
| "Type a step of your own." | `python experiments\live_demo.py try "Click the login button and verify the page"` | Live detection on text the examiner wrote | 10 s |
| "And the mapping?" | `python experiments\live_demo.py score --mapping` | Fast 77.6% / Semantic 67.1% / Deep 72.9% on the 85 steps with a chosen implementation (Section 5.2.13) | about 2 min |

Before the evaluation:
- Run each command once on the laptop you'll use. The first run loads spaCy and takes a few seconds longer.
- `real_projects/` (next to `BDD_Testing/`) must be present; the held-out steps come from it.
- If you change a rule after `freeze`, the demo still runs, but the numbers will differ from the report. Don't change rules before the evaluation.
- If the human labels change after `freeze`, the demo shows them as **CHANGED**. That's by design.

---

## Sources

- PyNose: [arXiv 2108.04639](https://arxiv.org/abs/2108.04639) (Section IV-B, Table IV)
- Ahmed et al., MSR 2025: [arXiv 2408.05534](https://arxiv.org/abs/2408.05534), [SMU repository](https://ink.library.smu.edu.sg/sis_research/10501)
- Wang et al., ISSTA 2025: [arXiv 2502.06193](https://arxiv.org/abs/2502.06193), [ISSTA page](https://conf.researchr.org/details/issta-2025/issta-2025-papers/85/Can-LLMs-replace-Human-Evaluators-An-Empirical-Study-of-LLM-as-a-Judge-in-Software-E)
- Gilardi et al., PNAS 2023: [PMC10372638](https://pmc.ncbi.nlm.nih.gov/articles/PMC10372638), [arXiv 2303.15056](https://arxiv.org/abs/2303.15056)
- Zheng et al., NeurIPS 2023: [arXiv 2306.05685](https://arxiv.org/abs/2306.05685)
- Baltes, Wagner et al., guidelines: [arXiv 2508.15503](https://arxiv.org/html/2508.15503v3)
- Pangakis et al. 2023: [arXiv 2306.00176](https://arxiv.org/abs/2306.00176); Keeping Humans in the Loop: [Microsoft Research page](https://www.microsoft.com/en-us/research/?p=1104534)
- Wang et al., CHI 2024: [Megagon Labs page](https://megagon.ai/human-llm-collab-annote-thru-llm-labels/), [OpenAlex record](https://api.openalex.org/works/doi:10.1145%2F3613904.3641960)
- ML job-postings study: [arXiv 2611.18915](https://arxiv.org/pdf/2611.18915)
