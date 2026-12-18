# NLP-based Mapping of BDD Specifications for Detection of Test Smells

An R&D tool that analyses [Gauge](https://gauge.org) BDD projects for **test
smells**, and maps every specification step to the step implementation that
realises it using NLP similarity. Results are served through a Flask dashboard
with a traceability matrix, smell reports and usage history.

The project has two halves, which are useful independently:

| | Phase 1 — Detection | Phase 2 — NLP Mapping |
|---|---|---|
| Question | *Which specification steps smell?* | *Which implementation does each step map to?* |
| Method | 58 active rule-based smell types over spec structure and step text | TF-IDF + 300-d word embeddings (optional: Sentence-BERT), cosine similarity |
| Engine | `smell_analysis.py` | `gauge_parser` → `nlp_preprocessor` → `feature_extractor` → `mapping_engine` |
| Language scope | Language-agnostic (`.spec` Markdown) | Python `@step` and Java `@Step` implementations, and Gauge concepts |

### Supervisor review changes (2026-11-17)

- **Upload a folder or many files.** The Specs page accepts several files, a
  whole folder (picker or drag and drop) or a project folder with its concepts
  and `.py` / `.java` step code. Each upload is stored in `uploads/<id>/` and
  analysed as its own set; it is never copied into `specs/`.
- **Cross-file smells only within what was analysed.** An upload is compared
  only with the files uploaded with it (a single file: no cross-file
  comparison). The whole project is compared only when the project is analysed.
  A banner shows which set is displayed, with a button back to the project.
- **Scenario names and comments are not analysed.** Rules on scenario titles
  (Verbose Scenario Names, Duplicate Scenario, Inconsistent Naming) were
  removed; `- ` lines are Gauge comments, not steps (only `* ` lines are steps).
- **Gauge-aware hard-coded data.** Quoted arguments, `<parameters>` and data
  table cells are Gauge's syntax for passing data and are not reported. Values
  typed into the step wording (`password secret123`, a date, an ID like
  `INV-2024`, an e-mail, a number) still are.
- **Heading underlines.** `====` marks the specification heading (its steps are
  context steps, not a scenario) and `----` a scenario, at any length (`==`, `--`).
- **History** records every analysis, upload, re-analysis and mapping run.
- **Ctrl/Cmd+click a step** in the dashboard's spec view to open its Python or
  Java implementation (or the concept, with the code of each concept step),
  resolved with Gauge's own matching rule, inline data tables included.

Phase 2 surfaces smells that are only visible by comparing the two levels:
**Orphaned Step** (no implementation maps to it), **Weak Step Mapping** (maps but
with semantic drift), and **Unmapped Step Implementation** (dead step code).

## Pipeline

```
gauge_parser.py       FR-001  .spec / .cpt / .py  ->  SpecFile, Scenario, Step, StepImpl, Concept
nlp_preprocessor.py   FR-002  lowercase -> tokenize -> stopwords -> lemmatize (<params> preserved)
feature_extractor.py  FR-003  349-d vector: 300 embedding + TF-IDF + POS ratios + domain features
mapping_engine.py     FR-004  cosine similarity, threshold 0.50 -> TraceabilityMatrix
segmentation.py       FR-007  User Action / System Action / System Response / Not Identified
mapping_smells.py     FR-005  mapping-level smells, merged with the Phase 1 detector rows
report_generator.py   FR-006  traceability.csv + smell_report.csv + CLI summary
usage_history.py      FR-008  session history, per-project trends, filters
evaluation.py         NFR-001/002  accuracy and precision/recall/F1 vs ground_truth/
```

Every NLP stage degrades gracefully: pass `nlp=None` (or run without spaCy
installed) and the modules fall back to deterministic regex/keyword behaviour.
That is what makes the test suite fast and reproducible, and it powers the
dashboard's "Fast (TF-IDF)" mode.

## Setup

Requires **Python 3.13** (the verified environment is `.venv313`).

```bash
python -m pip install -r requirements.txt
python -m spacy download en_core_web_sm
python -m spacy download en_core_web_md

# optional: Sentence-BERT for the "Deep" mapping mode and the experiments
python -m pip install -r requirements-experiments.txt
```

Note: the repository also contains `.venv`, `.venv-test` and `.venv313`. Only
**`.venv313`** works; the others were built against a different machine's
interpreter. Point your editor's Python interpreter at `.venv313` or spaCy will
appear to be missing.

## Usage

### Dashboard

```bash
python app.py            # then open http://localhost:5000
```

Sign in with `admin` / `admin123` (admin) or `user` / `user123` (analyst).
Credentials live in `users.json`, stored as scrypt hashes (a plain-text password
added by hand is hashed automatically on first load). **The JWT secret has a
development default** — acceptable for a demo, not for deployment. Override it
with the `BDD_SECRET_KEY` environment variable.

**New analysis** (top of the sidebar) uploads spec files or a whole Gauge project
folder; files uploaded together are analysed together. While an upload is shown,
**Add files** puts more files into the *same* analysis (a file with the same name
replaces the old version) and every file of the set is analysed again, so
cross-file smells include the new files; a file can also be removed from the set
on the Spec files page. The bar at the top of every page says exactly which files
are shown, and **Re-analyze** scans those files and nothing else: the example
specs that come with the tool (`specs/`), or the files of the upload being shown.
It cannot reach the rest of a project you uploaded part of, because the browser
only sends the files you chose. **Your analyses** on the New analysis page
switches between earlier uploads and the example specs.

Sidebar sections: **Overview**, **Spec files** (every spec with its findings; open
one to see each finding on its line next to the source), **Smells** (findings
grouped by type, with what each means and how to fix it, plus a guide to every
smell the analyzer knows), **Step → code** (traceability), **History**,
**Reports**, Settings (plus Admin for admin users). Press `?` in the dashboard for
the glossary and shortcuts.
Every view has its own URL (e.g. `#/spec/shopping.spec?line=14`), so links can
be shared and the back button works.

The dashboard summarizes **smell-analysis findings**, not Gauge execution
results. “No Findings” means a spec has zero detected smells; it does not mean
the Gauge spec was run or passed. A real-project corpus may have no zero-finding
specs if the analyzer reports at least one finding for every spec.

The dashboard has no external dependencies — no CDNs, icon fonts or web fonts;
charts and icons are built in — so it works fully offline.

Traceability offers up to three mapping modes: **Fast** (TF-IDF word overlap,
seconds), **Semantic** (TF-IDF + 300-d word embeddings) and **Deep**
(Sentence-BERT whole-sentence meaning — shown only when
`requirements-experiments.txt` is installed). Deep was the most accurate on
reworded steps in the paraphrase experiment (see *Evaluation*), so it is the
default whenever it is available — in the dashboard (until you pick another
mode) and in `run_on_project.py`.

### Command line

```bash
python smell_analysis.py                  # Phase 1: writes smell_report.csv + test_results.json
python mapping_engine.py .                # Phase 2: traceability matrix summary
python mapping_smells.py .                # mapping-level smells + segment distribution
python report_generator.py . reports      # both CSV reports + CLI summary
python evaluation.py .                    # smoke test against the tiny ground_truth/ set
python usage_history.py view              # past analysis sessions
```

## Evaluation

`evaluation.py`'s built-in set (4 mappings, 2 smells) is a smoke test, and the
script says so. The reportable evidence lives in `experiments/` — see
`experiments/README.md`:

- **Paraphrase benchmark** (`experiments/paraphrase/`): 124 cases over the
  project's 26 implementations, comparing exact match, edit distance, TF-IDF,
  word embeddings, the combined model and Sentence-BERT, with bootstrap
  confidence intervals and cross-validated thresholds. Key result so far:
  exact matching finds 1% of reworded steps; Sentence-BERT 88.5%; the classic
  modes 56–60%. *The rewordings are AI-drafted and must be reviewed by the team
  before the numbers are cited.*
- **Experiment 2 - annotation study with LLM annotators**
  (`experiments/annotation/`): two blind LLM annotators and a blind
  adjudicator, a development round and a held-out round of 400 steps each.
  Held-out result with the frozen rules: precision 0.755, recall 0.659,
  F1 0.704 on real steps (κ between annotators 0.555). The human workbooks are
  still available for an optional human study.
- **Seeded-smell benchmark** (`experiments/seeded/`, `seeded_test/`): 244
  cases with known smells per benchmark, written blind from the definitions.
  Held-out: F1 0.796, 89% of planted smells found.
- `docs/THREATS_TO_VALIDITY.md` — a draft limitations chapter.

Any of these can be pointed at another Gauge project by passing its root as the
argument, or by setting `SPECS_ROOT` for the Phase 1 detector.

Useful environment variables: `SPECS_ROOT`, `RESULTS_FILE`, `SMELL_REPORT_CSV`,
`USERS_FILE`, `ACTIVITY_LOGS_FILE`, `HISTORY_FILE`, `PROJECT_ROOT`,
`BDD_SECRET_KEY`, `BDD_HOST`, `BDD_PORT`, `BDD_DEBUG`.

### Tests

```bash
python -m pytest tests -q
```

308 tests, about a minute and a half (most tests use the `nlp=None` fallback;
a few load the spaCy models; the Deep-mode test runs only when Sentence-BERT is
installed). `tests/test_precision_fixes.py` and `tests/test_dev_round_fixes.py`
hold paired tests per rule fix: the false alarm is gone, and the genuine smell
is still caught.
`pytest.ini` limits collection to `tests/`.

## Running the Gauge specs themselves

Analysis never executes anything, so Gauge is **not** required to use this tool.
It is only needed to run the bundled example specs:

```bash
gauge validate specs
gauge run specs/calculator.spec specs/calculator_subtract.spec specs/vowels.spec
```

Six specs are fully valid and executable: the three activeadmin Selenium specs
(`CustomerLogout`, `CustomerSignup`, `PlaceOrder`, which need the SUT running)
and the three self-contained examples (`calculator`, `calculator_subtract`,
`vowels`, which need nothing).

**The remaining specs in `specs/` are research fixtures, not broken files.** They
deliberately contain smells, malformed tables and steps with no implementation,
because they are the corpus the detectors are measured against. Orphaned steps
there are a *finding*, not a defect — do not "fix" them by adding stub
implementations, or the Orphaned Step results disappear.

If you add a data-driven spec, put its table **directly under the spec heading**.
A table placed after a step is passed to that step as a single `<table>`
argument, which changes the step signature so it no longer matches its `@step`
and breaks both `gauge run` and editor go-to-definition.

## Layout

```
app.py                  Flask API (~40 routes: auth, results, specs, exports, traceability, history)
auth.py                 JWT auth, roles, activity log
smell_analysis.py       Phase 1 detection engine (58 active rule-based smell types)
severity.py             single source of truth for High/Medium/Low
export_reports.py       CSV / Excel / PDF / Markdown / HTML report builders
dashboard/              templates/ + static/ (vanilla-JS SPA)
specs/                  spec corpus (+ concepts/*.cpt)
step_impl/              Python @step implementations
ground_truth/           tiny hand-labelled smoke-test set
experiments/            paraphrase benchmark, annotation study, seeded benchmark (the real evaluation)
docs/                   threats-to-validity draft, project guides (PDF)
tests/                  pytest suite
reports/                generated CSV reports
```

### Running on another Gauge project

```bash
python run_on_project.py ../real_projects/gauge-tests-master           # analyse
python run_on_project.py ../real_projects/python-selenium-master --serve  # + dashboard
```

Phase 1 runs on any Gauge project; Phase 2 runs when the project has Python
`@step` or Java `@Step` implementations and says so explicitly when it does not. The spec folder
is auto-detected (`--specs` to override).

Four real repositories are checked out in `../real_projects/` — **beside** this
project, not inside it, because Gauge scans a project's whole tree for `.cpt`
files and a nested Gauge project causes "Duplicate concept definition" errors.
See `REAL_DATA_VALIDATION.md` for measured results.

## Documentation

- `PROGRESS.md` — sprint-by-sprint build log; the best entry point
- `AUDIT_REPORT.md` — internal audit: false-positive/negative review per detector
- `REAL_DATA_VALIDATION.md` — results on four real GitHub Gauge repos, and the
  five bugs that exercise exposed
- `EXTERNAL_VALIDATION_REPORT.md` — earlier benchmark against 10 real Gauge repos
- `TESTING_GUIDE.md` — smell catalog with one trigger example per type
- `experiments/README.md` — how to run and report the evaluation experiments
- `docs/THREATS_TO_VALIDITY.md` — draft limitations chapter
- `docs/What_We_Changed_and_Next_Steps.pdf`, `docs/Project_Guide.pdf` — plain-English guides

## Known limitations

These are scoped decisions, documented rather than hidden:

- **Mapping supports Python and Java step code.** JavaScript/C#/Ruby step
  implementations are out of scope; Phase 1 still works on those projects
  because `.spec` files are language-independent.
- **Mapping is O(steps × impls)** — each step is compared with every
  implementation one row at a time, so memory stays small; time grows with
  project size. NFR-004 (500 steps in under 60 s) is met.
- **Two spec parsers** exist (`gauge_parser.py` and `smell_analysis.py`'s own
  regex parsing). They agree today; unifying them is a deliberate deferred
  refactor because it touches the most heavily tested module.
- **Most detectors are keyword/pattern rules** (transparent, but they can flag
  harmless wording), and related smells can fire together on one step — the
  dashboard shows both the number of findings and the number of distinct
  places. Measured on held-out steps, smell F1 is 0.70 (real steps) to 0.80
  (seeded benchmark), below the 0.80 target of NFR-002. See
  `docs/THREATS_TO_VALIDITY.md`.
- **Experiment 2 used LLM annotators**, not people; a human study can still be
  run with the prepared workbooks.
