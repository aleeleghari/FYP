# Threats to validity — draft

A starting draft for the thesis chapter, based on what the code actually does.
Rewrite it in your own words and update it with your final numbers.

## Construct validity — are we measuring the right thing?

* **Many detectors are lexical rules.** Most of the 64 rule-based smell types
  fire on keywords or patterns rather than on meaning. Examples: *Untestable
  Steps* fires on frequency words such as `usually`; *Steps with External Data
  Sources* fires on words like `api` or `database`; *Insufficient Waits* fires
  on a fixed delay such as "wait 5 seconds". Such rules are transparent and fast
  but can flag harmless wording and miss paraphrased instances. Only *Multiple
  Actions per Step* (spaCy dependency parse) and *Hard-Coded Named Entity*
  (spaCy NER) use statistical models; *Duplicate Step (Cross-File)* and *Steps
  with Missing Assertions* use structure (Gauge step identity, word stems, step
  order in the scenario).
* **Smells overlap.** One step can trigger several related smells (a long step
  can be *Long Step Name*, *Verbose*, *Hard-to-Understand* and *Multiple
  Actions* at once), and some pairs overlap in content (*External Resource
  Dependency* / *Hard-Coded URL*). Totals therefore count findings, not distinct
  problems; the dashboard also shows the number of distinct places (spec lines)
  with findings, and per-type precision/recall is the meaningful unit.
* **Severity levels are expert-assigned** (`severity.py`), not empirically derived.
* **"Mapping accuracy" depends on what counts as correct.** Some implementations
  are genuinely equivalent (the `Log out` concept vs. `logOutTheCustomer`); the
  paraphrase benchmark accepts all equivalent targets explicitly, and the
  annotation study lets people choose.

## Internal validity — could something else explain the results?

* **Thresholds.** Detector thresholds (e.g. long step > 120 characters, more
  than 5 parameters) were set by the developers. The mapping thresholds were
  checked by cross-validation in the paraphrase experiment (Semantic 0.50,
  confirmed by 0.48/0.49; Deep 0.40 from 0.43/0.38) — but on a small benchmark.
* **Paraphrase data was drafted by an AI assistant.** Its wording style may
  favour some methods. Mitigation: team review, plus rewordings written by team
  members; report who wrote and reviewed the data.
* **Transductive TF-IDF.** The vocabulary is fitted on the specs being mapped
  (as the tool does in use). This is realistic but means scores depend on the
  corpus.
* **The fixture corpus was written to contain smells.** Results on it overstate
  prevalence; the annotation study reports real projects separately.
* **The 2026-11 precision fixes were designed on the fixture corpus.** Twelve
  rules were narrowed after a single-reviewer check of the 415 findings on the
  22 example specs. A precision figure computed afterwards on those same specs
  is optimistic by construction (the single-reviewer estimate was ≈93%; the
  independent development round measured 0.51).
* **Rules were tuned on the Experiment 2 development round.** About twenty
  rules were fixed using its errors. Only the held-out round (new steps, new
  annotator agents, new seeded benchmark, rules frozen and hash-checked) is
  reported as evidence. 177 of its 400 steps share their exact wording with a
  development step, because Gauge suites repeat steps; the score on the 223
  steps with unseen wording (F1 0.719) is reported separately.
* **Annotators cannot see data tables.** A step is shown without the table
  that follows it, so a check whose expected values live in that table looks
  vague. This explains 28 of the 35 missed Unclear Assertions in the held-out
  round; the development-round labels had treated the same wording as clear.

## External validity — does it generalise?

* **Mapping is Python-only.** Java/JavaScript/C#/Ruby step implementations are
  not parsed; smell detection is language-independent.
* **Small number of projects.** Evaluation uses this project plus four public
  Gauge repositories (one with Python step code). The 26 implementations in the
  paraphrase benchmark come from one application domain (an online store) plus
  two small examples.
* **Gauge only.** Cucumber/Gherkin feature files are not supported.
* **English only.** Preprocessing, stop-word lists and embeddings are English.

## Reliability — would someone else get the same results?

* Code, data, seeds and scripts are in the repository; experiments are
  deterministic (fixed seeds, pinned library versions in `requirements*.txt`).
* **The annotators are LLMs, not people.** Experiment 2 used two blind agents on
  different models (Claude Opus, Claude Sonnet) and a blind adjudicator, because
  no human annotators were available. Their agreement is moderate (κ 0.525 and
  0.555), they come from one vendor and may share blind spots, and a different
  run could label differently. The seeded benchmarks were also written by an
  LLM, from the definitions only. Labels, decisions and reasons are kept in the
  study folders, and the prepared human workbooks allow a human replication.
* Cohen's kappa reports how consistent the annotators are, and the
  adjudication files document every resolved disagreement.

## Earlier claims to retract or qualify

* "Mapping accuracy 100%" and "smell F1 1.00" came from 4 mapped steps and 2
  planted smells. They are smoke tests, not evidence; replace them with the
  experiment results.
* "Indicative strict precision ≈93%" (2026-11-14) was a single-reviewer estimate
  on the corpus the fixes were designed from. Report the held-out Experiment 2
  figures instead (precision 0.755, F1 0.704 on real steps).
