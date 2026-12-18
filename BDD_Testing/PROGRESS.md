# PROGRESS — NLP-based Mapping of BDD Specification for Detection of Test Smells

Living tracker for the FYP-II build. Updated after every sprint.

## Direction (confirmed with the team)
Build the missing pieces so the **code matches the report**: NLP mapping engine,
traceability, feature extraction, specification segmentation, and usage history.
Keep the existing rule-based smell detector (`smell_analysis.py`) intact and
integrate with it rather than rewriting it.

Decisions:
- **Embeddings:** use spaCy `en_core_web_md` (ships 300d GloVe-trained vectors)
  + TF-IDF, instead of a standalone gensim/GloVe download. Satisfies the
  report's "GloVe 300d" intent with a lighter footprint on the existing spaCy stack.
- **Corpus:** real Gauge `@step`-decorated implementations. The existing
  activeadmin Selenium example is being restored to real `@step` form, plus one
  small self-contained example project for runnable spec↔impl variety.

## Environment notes (this machine)
- Working interpreter: **Python 3.13** at `C:\Users\user\AppData\Local\Programs\Python\Python313`.
- Project venv: **`.venv313/`** (freshly created; the old `.venv`, `.venv-1`,
  `.venv-test` are all broken — built against a different machine's interpreter).
- `git` is **not** installed / not on PATH. Gauge CLI is at `C:\Gauge\gauge.exe`.

## Overall status
**All 10 sprints complete.** The NLP-mapping half described in the report is now
built and integrated: parser → preprocessing → feature extraction → mapping +
traceability → segmentation → mapping-level smells → reports → history →
evaluation → dashboard endpoints. **105 tests passing.** Report success criteria
met on ground truth: mapping accuracy 100% (NFR-001 ≥85%), smell F1 1.00
(NFR-002 ≥0.80).

## Sprint status
| # | Sprint | Status |
|---|--------|--------|
| 1 | Real Gauge corpus + Parser module + test harness | ✅ Complete |
| 2 | NLP Preprocessing (`nlp_preprocessor.py`, FR-002) | ✅ Complete |
| 3 | Feature Extraction (`feature_extractor.py`, FR-003) | ✅ Complete |
| 4 | Mapping Engine + Traceability Matrix (`mapping_engine.py`, FR-004) | ✅ Complete |
| 5 | Specification Segmentation (`segmentation.py`, FR-007) | ✅ Complete |
| 6 | Mapping-aware smell integration (`mapping_smells.py`, FR-005) | ✅ Complete |
| 7 | Reports: Traceability + Smell Report + CLI (`report_generator.py`, FR-006) | ✅ Complete |
| 8 | Usage History (`usage_history.py`, FR-008) | ✅ Complete |
| 9 | Evaluation Suite (`evaluation.py`, NFR-001/002) | ✅ Complete |
| 10 | Dashboard integration (`app.py` endpoints) | ✅ Complete |

## Sprint history

### Sprint 1 — Real Gauge corpus + Parser module + test harness ✅
- Added `gauge_parser.py`: parses spec structure (ATX+setext headings →
  spec title / scenarios / steps, BDD-keyword tagging, `<params>`, data tables)
  and extracts `@step("...")` implementations via `ast` (aliases, list form,
  qualified decorators). Exposes `SpecFile`, `Scenario`, `Step`, `StepImpl`,
  `GaugeProject`, `load_project()`.
- Restored real `@step` decorators to the activeadmin Selenium example
  (`logIn/logOut/placeOrder/signUp/appLauncher/utils.flashMessages`) — step
  text taken from the concept files → 13 real `@step` impls.
- Added two self-contained example projects (no browser/SUT): `calculator.py`
  + `calculator.spec` (3 impls, `multiply` intentionally unmapped) and
  `vowel_counter.py` + `vowels.spec` (2 impls). Total **18 `@step` impls**.
- Stood up `pytest` under `tests/` (`conftest.py` puts project root on path).
  **11 tests, all green.**
- Verified the existing detector still runs on the expanded corpus (20 specs).

### Sprint 2 — NLP Preprocessing (`nlp_preprocessor.py`, FR-002) ✅
- Pipeline: lowercase → non-alphanumeric strip (keeps `< >` param delimiters &
  `_`) → spaCy tokenize → stopword removal with BDD-keyword whitelist
  (given/when/then/and/but) → lemmatization.
- `<param>` placeholders preserved verbatim (processed around, not through,
  spaCy) so they stay symmetric across spec/impl for mapping.
- Graceful fallback: regex tokenizer + small stopword set when spaCy/model
  absent (inject `nlp=None`). API: `NLPPreprocessor`, `PreprocessResult`
  (`.tokens`, `.normalized_text`, `.is_empty`), `clean_text()`,
  module-level `preprocess()`.
- Installed spaCy + `en_core_web_sm` into `.venv313`.
- **13 tests** (fallback deterministic + spaCy lemmatization); full suite now
  **24 passing**.

### Sprint 3 — Feature Extraction (`feature_extractor.py`, FR-003) ✅
- Per-step `StepFeatures`: linguistic (POS distribution/ratios, NER,
  dependency relations + tree depth), contextual (TF-IDF fitted over the whole
  corpus, bi/tri n-grams, 300-d embedding = mean of token vectors), domain
  (BDD keyword, action verb, param count, complexity = tokens + dep depth).
- `.combined_vector()` concatenates L2-normalized blocks into one vector
  (349-d on the current corpus: 300 emb + 28 tfidf + 13 pos + 8 domain),
  consistent across all steps — ready for cosine mapping in Sprint 4.
- OOV tokens (`<param>` placeholders, GloVe-missing words) → zero-vector
  fallback, logged (UC-003 alternate flow).
- Uses `en_core_web_md` (300-d GloVe-style vectors); reuses one spaCy model for
  both features and preprocessing. Graceful zero-embedding fallback if md
  absent. Installed `en_core_web_md` into `.venv313`.
- **13 tests** (deterministic TF-IDF/domain/shape + md embeddings/POS/semantic
  similarity/OOV); full suite now **37 passing**.

### Sprint 4 — Mapping Engine + Traceability Matrix (`mapping_engine.py`, FR-004) ✅
- Cosine-similarity mapping of every spec step to its best `@step` impl over a
  shared TF-IDF + embedding space; configurable `threshold` (default 0.50) →
  Orphaned Step; `confidence` = margin between best and 2nd-best impl.
- `TraceabilityMatrix` (links, unmapped_impls, coverage, mapped/orphan counts,
  `to_rows()`); `MappingEngine.map_project()` + `map_project_dir()`.
  Representations: `combined` (default) / `embedding` / `tfidf`.
- Real-project run: 207 steps, 93 mapped / 114 orphaned (45% coverage);
  self-contained examples map **exactly** (add→add 1.00, subtract→subtract 1.00,
  word→word_has_vowels); unused impls (UI no-ops, multiply) surface as unmapped.
- **12 tests** (deterministic mapping/orphan/threshold/unmapped + md
  integration); full suite now **48 passing**.

**Known limitation (for Sprint 6/9):** on the activeadmin corpus many spec steps
are *concept-level* (defined in `.cpt`, expand to `@step` calls), so they map to
`@step` impls only fuzzily — a few land semantically-wrong at just-above-threshold
with low confidence (e.g. "Log in with customer name…" → logOutTheCustomer). This
is expected surface-similarity behaviour; the confidence/threshold expose it, and
Sprint 6 (mapping-level smells) + Sprint 9 (evaluation/tuning) will address it.
Optionally: add concepts as mapping targets to raise legitimate coverage.

### Sprint 5 — Specification Segmentation (`segmentation.py`, FR-007) ✅
- Labels every step **User Action / System Action / System Response / Not
  Identified** via ordered rules: assertion wording → System Response; hedge
  wording → Not Identified; dependency-parsed subject agent (human→User,
  system→System); imperative action verb → User Action; BDD-keyword fallback;
  else Not Identified.
- Reproduces the report's shopping.spec worked example (the 3 clear cases:
  enter/click → User Action, check/verify → System Response, maybe/some → Not
  Identified).
- `SegmentConfig` loadable from **YAML or JSON** (FR-007-06): custom agent/verb
  lists + keyword overrides. spaCy dependency path with word-list fallback.
- Added `Step.segment`; `segment_project()` labels in place; segment flows into
  `TraceLink`/`to_row()` as the **Segment column** (FR-007-04). Installed PyYAML.
- **13 tests** (rules, worked example, YAML/JSON config, spaCy dependency,
  project labeling + mapping passthrough); full suite now **63 passing**.

### Sprint 6 — Mapping-aware smell integration (`mapping_smells.py`, FR-005) ✅
- New **mapping-level smells** (only visible by comparing the two levels):
  Orphaned Step (no impl maps), Weak Step Mapping (maps but score < 0.65 →
  semantic drift), Unmapped Step Implementation (dead `@step` code). Same row
  schema as `smell_analysis.py` + a `segment` column.
- `enrich_with_segments()` back-fills segment labels onto the single-level
  detector rows (FR-005 smell-by-segment grouping).
- `run_mapping_pipeline()` (load→segment→map→detect) and `full_analysis()`
  (merges `smell_analysis` detector rows + mapping smells, all segment-tagged,
  with the traceability matrix). Both accept injectable segmenter/engine.
- Real run (combined/md): 114 orphaned + weak + 10 unmapped impls surfaced;
  segment distribution ≈ 107 User / 8 System / 60 Response / 32 Not Identified.
- **12 tests**; full suite now **72 passing**. (Fixed a pytest fixture-scope
  mismatch — `project_root` is now session-scoped.)

### Sprint 7 — Reports + CLI summary (`report_generator.py`, FR-006) ✅
- **Traceability Report** CSV (FR-006-01): step → mapped impl, similarity,
  confidence, status, segment.
- **Smell Report** CSV (FR-006-02/03): type, scenario, step, segment, **severity**
  (High/Medium/Low), and the **refactoring proposal** (`exact_fix`). Formula-
  injection-safe cells, UTF-8-BOM for Excel.
- **CLI summary** (FR-006-04): steps analyzed, mapping coverage, total smells,
  by-type / by-severity / by-segment (FR-007-05 grouping).
- `generate_reports()` runs the full pipeline (or takes a precomputed result) and
  writes both CSVs. Real run: 207 steps, 483 smells (230 High / 174 Med / 79 Low).
- **11 tests**; full suite now **79 passing**. Reports land in `reports/`.

### Sprint 8 — Usage History (`usage_history.py`, FR-008) ✅
- `SessionRecord` with all FR-008-02 fields (session_id, analyst_id,
  project_path, timestamp, total_steps, total_smells, smells_by_type,
  mapping_accuracy, duration_seconds). Human-readable JSON (FR-008-07).
- `HistoryManager`: record (atomic write), view newest-first (FR-008-03),
  filter-by-smell (FR-008-04), per-project trend delta (FR-008-05), and
  confirmed-only `clear()` — never auto-deletes (FR-008-06).
- Robust: corrupt file backed up `.broken` + fresh start; non-writable dir →
  non-fatal no-op (UC-008 alternate flows).
- `argparse` CLI (`view`/`filter`/`trend`/`clear`) + `generate_reports(...,
  record_history=True)` hook.
- **12 tests**; full suite now **91 passing**.

### Sprint 9 — Evaluation Suite (`evaluation.py`, NFR-001/002) ✅
- `Metrics`/`prf` (precision/recall/F1, zero-safe); `evaluate_mapping()`
  (accuracy vs expected impl / orphan); `evaluate_smells()` (bounded P/R/F1 over
  annotated lines); `compare_tools()` scaffold for BDD-SpecTest benchmarking.
- Ground truth: `ground_truth/eval_set.json` (mapping by step_text on the
  self-contained specs; smells per line on `ground_truth/eval_smells.spec`).
- `run_evaluation()` end-to-end + `format_evaluation()` CLI.
- **Results:** mapping accuracy **100% (4/4)** ≥ NFR-001 85%; smell **F1 = 1.00**
  (P 1.0 / R 1.0, both planted smells caught, 0 FP/FN) ≥ NFR-002 0.80.
- **8 tests** (metric math, mapping/smell eval, tool comparison, end-to-end
  target check); full suite now **99 passing**.

### Sprint 10 — Dashboard integration (`app.py` + frontend) ✅
- New Flask API endpoints (token + user protected):
  `GET /api/traceability` (runs the mapping pipeline; returns matrix rows,
  segment distribution, coverage, mapping smells, unmapped impls; records a
  usage-history session), `GET /api/history` (list + `?project=`/`?smell=`
  filters), `GET /api/history/trend`.
  `?representation=combined` for embeddings, default `tfidf` for speed.
- App startup stays light (mapping modules imported lazily inside routes).
- **Frontend UI added** (`dashboard.html` + `app.js` + `style.css`): two new
  sidebar tabs —
  * **Traceability**: "Run Mapping" button, KPI cards (steps/mapped/orphaned/
    coverage), a segment doughnut (Chart.js), unmapped-implementations panel,
    and a filterable step→implementation table (segment chips, mapped/orphan
    badges, similarity/confidence). Fast (TF-IDF) vs Semantic (embeddings) toggle.
  * **History**: session table + trend pill (▲/▼ smell delta), smell-type filter.
  Verified: node `--check` passes on app.js; Flask test client confirms both
  sections render and all endpoints return 200.
- **6 backend tests** via Flask test client; full suite **105 passing**.
- ⚠️ The dashboard loads Chart.js / Font Awesome / Google Fonts from CDNs — needs
  internet at demo time (or vendor them locally; see PROGRESS "optional polish").

### Gap closure — paper claims that were missing from code ✅
Addressed a review that flagged features named in the paper but absent in code:
- **New smell detectors** (paper Table 1.1) in `smell_analysis.py`: Steps with
  SQL Queries (#25), Steps with Side Effects (#19), Unmaintainable Steps (#18),
  Hard-to-Understand Steps (#4), Unnecessary Negations (#13, now standalone),
  Steps with UI Assertions (#26), Unclear Setup Steps (#10), Steps with External
  Dependencies (#17). All wired into `analyze_text`, tested with trigger + clean
  cases.
- **NER now used** (not just extracted): new `find_hardcoded_named_entities()`
  uses spaCy `doc.ents` → **Hard-Coded Named Entity** smell (12 hits on the real
  corpus). Countered "spaCy loaded but `.ents` never used".
- **Severity in JSON**: `test_results.json` smell records now include a
  `severity` field (shared `severity.py` module, single source of truth for
  smell_analysis + report_generator). Verified: High/Medium/Low on every record.
- **Markdown + HTML reports**: `export_reports.build_markdown()` /
  `build_html()` (human-readable, paper Section 4.3) + `/api/export-markdown`
  and `/api/export-html` endpoints + **two new Reports buttons** in the dashboard.
- Real run: 422 smells (was 379). **17 new tests**; full suite **122 passing**.

### Internal audit (pre-external-testing) ✅
Full audit in `AUDIT_REPORT.md`. Implemented safe, high-value fixes:
- Narrowed `CONDITIONAL_RE` (removed `when/should/could/might/may`) — killed a
  major false-positive + the ambiguous/conditional rule collision.
- Restricted NER labels to PERSON/ORG/GPE — fewer false entity hits.
- Removed dead code (unused registry dicts + `analyze_enhanced_specifications`).
- Result: 422 → 412 smells (fewer false positives), **122/122 tests still pass**.
Recommendations (not auto-applied, to preserve recall/behaviour): thresholds/
per-smell config file, unify the two spec parsers, single spaCy parse per step,
severity colouring in the Results UI, `datetime.utcnow()` deprecation fix.

### Internal optimization pass ✅
Implemented the safe, behaviour-preserving improvements from the audit:
- **spaCy Doc cache** (`_nlp_doc`, `lru_cache`) in `smell_analysis.py` — the
  multi-action + NER checks no longer re-parse repeated step texts.
- **Traceability result cache** in `app.py`, keyed by a spec/impl file
  fingerprint — repeated "Run Mapping" clicks: **14.24s → 0.11s (~130× faster)**.
- **Dead code removed**: 16 orphaned `detect_*` helpers + the obsolete
  `_removed_enhanced_analysis_example` stub (**-162 lines**).
- **Results UI**: per-smell **severity badges** (High/Medium/Low) + a severity
  **filter bar** in the detail modal.
- **Dark mode** now covers all new components (severity badges, segment chips,
  mapping/trend/orphan badges, filter buttons).
- **`datetime.utcnow()` deprecation** fixed in `auth.py` (+ test helper).
- **Not done (by design):** full unification of the two spec parsers — it can't
  be made behaviour-preserving + low-risk (subtly different regexes feed the most
  heavily-tested module), so it stays deferred rather than risk recall/tests.
- Result: precision up (422→412 smells earlier), **122/122 tests still pass**.

### External validation on real GitHub Gauge repos ✅
Full report in `EXTERNAL_VALIDATION_REPORT.md`. Benchmarked **10 real repos**
(getgauge/gauge-tests, taiko, java/python/ruby/csharp examples, a 1031-spec
scale project): **1116 specs / 2288 scenarios / 5628 steps, 0 parse failures**.
Found + fixed **5 evidence-based false-positive patterns** (each traced to a
repo, recall preserved, 122/122 tests still pass):
- Invalid Gauge Syntax: `=>`/arrows no longer flagged as unbalanced brackets (gauge-tests, 83→~0).
- Formatting Issues: only internal double-spaces, not trailing whitespace (gauge-tests, 454→0).
- Hard-Coded Named Entity: filter identifiers/acronyms/param fragments (taiko+gauge-tests, 145→55).
- Ambiguous Step: dropped `should`/`could` (BDD assertion modal) (gauge-tests, 353→~0).
- Unmaintainable Steps: locator regex ignores URLs (taiko, 88→~0).
Net: **2802 → 1732 detections (~1070 false positives removed, −38%)**.
Confirmed strengths: robust parser, language-agnostic spec-level detection.
Remaining (next phase): mapping is Python-only, no Gauge Concept (.cpt)
resolution (→ low coverage on concept-heavy specs), and O(n²) mapping doesn't
scale to 1000+ specs.

### Scope review + mapping completion (Gauge Concept resolution) ✅
Acted as scope guardian on the three benchmark-found mapping limitations:
- **Python-only step parsing → Out of Scope** (FR-001-04/assumptions fix impls to
  Python; other languages/frameworks are explicit FYP-II+ expansion). Documented.
- **Gauge Concept (.cpt) resolution → In Scope, IMPLEMENTED** — concepts are a
  native Gauge construct used by the project's own dataset; resolving them serves
  the stated "map spec steps to their implementations" objective with the same
  NLP cosine method (no new language/framework). `gauge_parser` now parses `.cpt`
  (Concept dataclass + `concepts_as_impls`); `map_project` includes concepts as
  targets. **Measured: python-selenium coverage 11.1% → 55.6%.**
- **O(n²) scalability → Out of Scope** — NFR-004 requires 500 steps/60s, verified
  met (500 steps in ~20s); 1000+ specs exceeds spec and is handled by a graceful
  scale-guard. Documented.
- No scope creep: same research contribution, same architecture. **127 tests pass.**

### Gauge correctness pass — specs runnable + editor go-to-definition ✅
Fixed the reason step-to-implementation navigation (Ctrl+click in VS Code) did
not work, plus two latent bugs it was masking. Verified with `gauge validate`
and `gauge run`, not just by inspection.
- **Root cause — data tables in the wrong place.** In Gauge a data table must sit
  directly under the *spec heading* for its columns to become dynamic parameters.
  A table written *after a step* is instead passed to that step as one `<table>`
  argument, so `Add <a> and <b> to get <result>` became
  `Add <a> and <b> to get <result> <table>` and matched no `@step`. Every
  `<param>` also failed to resolve (`Dynamic parameter <a> could not be
  resolved`), which made the spec unparseable — and the Gauge LSP cannot serve
  `textDocument/definition` or codeLens on a spec that does not parse. Fixed in
  `calculator.spec` and `vowels.spec` by moving the tables to spec level.
- **`calculator.spec` split.** A Gauge data table is spec-level and drives every
  scenario in the file, and no single `(a, b, result)` row satisfies both
  `a + b = result` and `a - b = result`. Subtraction moved to the new
  `calculator_subtract.spec`; `ground_truth/eval_set.json` follows the step.
- **Latent bug: `subtract()` had its parameters swapped.** Gauge binds parameters
  *positionally in the order they appear in the step text*; `<b>` precedes `<a>`
  in `Subtract <b> from <a> to get <result>`, so the signature must be
  `(b, a, result)`. It was `(a, b, result)`, giving `4 - 10 != 6`. Never caught
  because the spec had never successfully run.
- **Result:** clean specs went from 3 to 6 (`calculator`, `calculator_subtract`,
  `vowels` join the three activeadmin specs). `gauge run` on the three examples:
  **9 scenarios, 9 passed**. Detector output is **unchanged** — 395 detections
  before and after, identical `(file, line, smell)` set. **127/127 tests pass**;
  mapping accuracy still **100% (4/4)**, smell **F1 still 1.00**.

### Path-resolution + cache-correctness fixes ✅
- **`auth.py` used working-directory-relative paths** (`users.json`,
  `activity_logs.json`) while `app.py` anchors everything to `BASE_DIR`. Starting
  the dashboard from any other folder made `load_users()` return an empty list,
  so **every login failed with "Invalid credentials"**. Now anchored to the
  module directory, with `USERS_FILE` / `ACTIVITY_LOGS_FILE` env overrides;
  `SECRET_KEY` is now overridable via `BDD_SECRET_KEY` instead of being
  hard-coded only. Verified: login succeeds with cwd set to `C:\Windows`.
- **`smell_analysis.py`** defaults (`SPECS_ROOT`, `OUTPUT_CSV`, `DASHBOARD_JSON`)
  anchored the same way, adding a `SMELL_REPORT_CSV` override. `app.py` already
  passed absolute values, so the dashboard flow is unaffected.
- **Traceability cache ignored `.cpt` files.** `_project_fingerprint()` hashed
  only `.spec`/`.md`/`.py`, so editing a Gauge concept — which *is* a mapping
  target via `concepts_as_impls()` — left the cached matrix stale. `.cpt` added.

### Documentation correction
Earlier entries cite **412** spec-level detections. The current code reports
**395** (measured on both the pre- and post-change corpus). The 412 figure
predates the external-validation precision fixes and is stale, not a regression.

### Real-project validation run + the 5 bugs it exposed ✅
Full results in `REAL_DATA_VALIDATION.md`; repositories in `../real_projects/`
(kept OUTSIDE this project: Gauge scans the whole project tree for `.cpt` files,
so a downloaded Gauge project inside it causes "Duplicate concept definition"
errors that break `gauge run` and editor go-to-definition).
Downloaded four **unmodified** public Gauge repos and ran the tool on them:
**70 specs / 1262 steps / 2118 detections across 3 implementation languages,
0 parse failures**, plus Phase 2 mapping on the Python repo at **94.4% coverage**.
Five defects the flat, hand-written fixture corpus structurally could not surface
(four share one root assumption — that specs live in one flat folder with unique
names):
- **Cross-file duplicate detection emitted one row per matching PAIR**, and its
  input was the accumulated smell rows (so a step with N smells counted N times).
  On gauge-tests, 299 real duplicated occurrences became **7634 rows — 88% of all
  output**. Now one row per occurrence: **8696 → 1420**.
- **Specs identified by basename** → gauge-tests' four different `validation.spec`
  files collapsed into one entry. Now keyed by specs-root-relative path.
- **`_build_dashboard_entry` could not locate nested specs**, so **45 of 46**
  gauge-tests specs had empty `specContent` in the dashboard. Now 0.
- **`/api/specs` used non-recursive `glob`** (listed **1 of 49**) and
  `/api/specs/<name>/content` stripped directories via `basename()`. Now
  recursive, with `basename()`'s traversal protection replaced by an explicit
  containment check (re-tested against `../`, URL-encoded and mixed-separator
  payloads).
- **Implementations reached only through a Gauge concept were reported as dead
  code** — python-selenium had **13 of 13** flagged "Unmapped Step
  Implementation" (real Gauge layers spec → concept → @step). Concept sub-steps
  now mark their targets as used, matched with Gauge's own step-identity rule
  (arguments replaced by placeholders). Down to 2; our own project 7 → 2.
- **Argument VALUES were vectorized as content words**, so a step written with
  literals did not match the same step written with parameters:
  `Log in with customer name "ScroogeMcduck" and "password"` mapped to
  `logOutTheCustomer` (0.66) while the correct concept scored 0.55 — because
  `"ScroogeMcduck"` was an OOV token where the concept had `<name>`. A step's
  identity is its template, so arguments are now stripped from both sides before
  vectorization (`abstract_arguments`). python-selenium: **94.4% → 100%
  coverage, 0 orphaned**; own corpus 47.3% → 54.6%.
  *First attempt substituted a shared `<arg>` placeholder — worse, because it
  occurs in every parameterized step and inflated similarity between unrelated
  ones (`Sum of <arg>...` scored 0.81 against `Multiply <arg>...`), and it
  silently destroyed the deliberate "multiply is unmapped" case.
  `test_real_project_reports_unmapped_impls` caught it. Removal, not
  substitution, is the fix.*
- Also: the dashboard's results file and mapping root were hard-coded to this
  project, so pointing it elsewhere silently showed our own results.
  `RESULTS_FILE` and new `PROJECT_ROOT` are now env-configurable.
- **`.vscode/settings.json`** now pins the interpreter to `.venv313` (plus pytest
  discovery), so spaCy/PyYAML/pytest stop showing as "not installed" in-editor.

### Front-end verification on real data (headless browser) ✅
Drove the dashboard in headless Chrome against `gauge-tests-master` and
`python-selenium-master` rather than trusting the API responses alone. It
renders real data correctly — 49 spec cards, 1420 smells, nested paths in the
Results table, and Traceability showing **18/18 mapped, 0 orphaned, 100%
coverage** with concept targets and similarity/confidence columns. Three defects
found and fixed in the process:
- **Per-file "Re-analyze" was broken for every nested spec.** The route rejected
  any name containing `/` with *"Invalid filename"*, and `analyze_single_file()` /
  `merge_single_file_results()` both ran the reference through `os.path.basename`,
  so they looked for a nested spec directly under the specs root. Added
  `resolve_spec_ref()` (specs-root-relative id + absolute path, with a
  containment check replacing `basename()`'s traversal protection, plus a
  basename fallback so the upload flow keeps working). Verified: re-analyse works
  on nested specs, `../` and URL-encoded traversal still refused.
- **Spec cards overflowed** once names became relative paths, forcing the page to
  scroll sideways. Added `min-width:0` / `overflow-wrap` to `.spec-card`.
- **`app.run(debug=True, host='0.0.0.0')`** exposed the Werkzeug interactive
  debugger — arbitrary code execution for anyone who can reach the port, on a
  campus or conference network. Debug is now opt-in via `BDD_DEBUG=1`, and the
  default host is `127.0.0.1` (`BDD_HOST` / `BDD_PORT` to override). This also
  stops the auto-reloader spawning a child process that outlived the parent.

**Scope discipline:** the concept-usage fix uses exact step-identity matching
*only* to answer "is this implementation ever invoked?" — a graph fact. The core
spec→implementation mapping remains NLP similarity, because that is the research
contribution: argument abstraction is a *preprocessing* change (drop the data,
keep the wording), not a change of method. Measured after it, **71% of mappings
still join steps whose wording differs from their target**, so the similarity
model is still what places them. Detector thresholds and smell definitions were
not touched; the duplicate fix changed how a finding is *reported*, not what
counts as a duplicate.

**Effect:** own-corpus detections 395 → **362** (entirely the duplicate
de-duplication); coverage 47.3% → **54.6%** with 94 steps still correctly
orphaned; **127/127 tests pass**; mapping accuracy **100%**, smell F1 **1.00**.
New `run_on_project.py` points the whole tool (and optionally the dashboard, via
`--serve`) at any Gauge project.

### Project hygiene ✅
- **`README.md` rewritten** — it was still the upstream `python-selenium` Gauge
  example's README and described a different project entirely.
- **`requirements.txt` rebuilt** from the verified `.venv313` versions, with the
  two spaCy model downloads documented. It previously described a Python 3.8 /
  spacy 3.4.4 workaround and omitted spacy, PyYAML and numpy, so it could not
  reproduce the environment.
- Removed `step_impl/.DS_Store`.

### Full-project health audit (2026-11-12) ✅
Verified end to end: `gauge validate` on the 6 executable specs (no errors),
`gauge run` (9/9 scenarios pass), 133/133 pytest, every API route, and a 40-step
headless-browser click-through of every tab, button and link. Fixed:
- `FeatureExtractor(nlp=None)` still loaded `en_core_web_md` → "Fast (TF-IDF)"
  mode took ~21s instead of ~6s; test suite 296s → 89s. Mapping results unchanged.
- Phase 2 keyed specs by basename (collided on gauge-tests' 4 `validation.spec`);
  now the specs-root-relative path, same as Phase 1. Concepts are now found
  anywhere in the project (as Gauge does), not only under `specs/`; mapping
  honours `SPECS_ROOT` / `--specs` instead of a hard-coded `<root>/specs`.
- Traceability UI: the Spec column opened the *implementation*. Now Spec → spec
  at the step's line, Implementation → @step/concept source line; unmapped
  implementations are clickable; Weak Step Mapping rows are flagged + filterable.
- Activity log: 887/1000 entries were auto-refresh `VIEW_RESULTS` polls.
- Admin panel re-bound listeners on every open (N create requests per click);
  create-user errors were not shown; logout with an expired token did nothing.
- Spec names containing quotes broke onclick handlers; "Show notifications" was
  unwired; Pro-only icon; missing favicon; sections kept stale scroll position.
- `/api/download/results` was unauthenticated; `/api/traceability` accepted any
  `representation`; `/api/run-random` ignored nested specs; CSV results' Details
  view 404'd; BOM in users.json/activity_logs.json broke login/logging.

### Health audit, part 2 — behaviour fixes (2026-11-12) ✅
Fixture specs deliberately keep their smells; these changes fix the tool.
- **Phrasal-verb particles kept** in preprocessing ("log in" ≠ "log out"). Before,
  both collapsed to "log", so `Log in with username … password …` mapped to the
  concept `Log out`; it now maps to `Log in with customer name …`. Own corpus
  54.6% → 55.1% coverage; python-selenium still 100%; eval still 100% / F1 1.00.
- **Cross-file duplicates over every step.** Detection only saw steps some other
  detector had already flagged, so clean duplicates were invisible: 19 → 72 on
  the own corpus, none of the old findings lost. Steps that *call a Gauge concept*
  are not reported (reusing a concept is this smell's recommended fix). Sparse
  similarity keeps memory linear on large projects. `full_analysis` /
  report_generator now include cross-file duplicates too (they were missing).
  Own-corpus detections: 362 → 415.
- **Selenium step modules could not be imported** (`webdriver_manager` was
  imported but never installed) — `gauge validate` passed because it reads step
  text statically, but `gauge run` of the activeadmin specs would fail. Driver now
  uses Selenium Manager (built into selenium ≥ 4.6); `HEADLESS=1` supported.
  `logOut` error path now resets `Driver.driver` instead of leaving a dead session.
- **Serving another project overwrote this project's `smell_report.csv`** (the
  committed one held gauge-tests rows). The CSV now lives beside RESULTS_FILE;
  `run_on_project --serve` passes it explicitly. Own outputs regenerated.
- `test_results_manager.py` (unused) lost its `__main__` demo, which wrote fake
  results over `test_results.json`. `python-pptx` documented as optional for
  `slides.py`. Checked: the "mojibake" in two fixtures was a real em-dash
  mis-displayed by the console — files are correct, no change.
- 6 regression tests added (`tests/test_health_fixes.py`): **139/139 pass**.

### Front-end rebuild (2026-11-13) ✅
`dashboard/` rewritten from scratch (same Flask API; one new endpoint).
- **Information architecture:** Overview · Specs · Smells · Traceability · History
  · Reports · Settings · Admin. Execution/Specs/Results merged into **Specs**
  (one table joining files on disk with their results, incl. "changed since
  analysis" and "not analyzed yet"); Analytics folded into Overview; new
  **Smells** view groups findings by type across all specs.
- **Spec drawer:** findings (grouped, severity-filterable, each with its fix) next
  to the highlighted source; click a finding → its line; click a marked line →
  only its findings; mapping chips (`→ add()`) on each step once a mapping exists.
- **Learnability:** getting-started checklist that ticks itself off, plain-language
  description for every smell type (`static/smells.js`), smell guide, glossary +
  shortcuts panel (`?`), explanatory hints on every metric, keyboard navigation
  (`/`, `g o|s|m|t|h|r`, `Esc`), hash routes for every view and spec line.
- **Efficiency:** zero external requests (inline SVG icons, system fonts,
  hand-built charts — no Chart.js / Font Awesome / Google Fonts, so it also works
  offline); ~160 KB total. Delegated events, paginated tables (50 rows), debounced
  search, only the active view renders. Auto-refresh polls the new
  `/api/results/version` and downloads results only when they change, never while
  the tab is hidden. Traceability CSV export is built client-side.
- **Charts** follow the data-viz method: status colours reserved for state and
  always paired with icon + label; segment palette validated (CVD + contrast) in
  light and dark; single-series bars with values at the tip.
- Light/dark/system theme, responsive down to phone width.
- Verified with a 44-step headless-browser run (all views, links, filters,
  exports, admin, keyboard, deep links, mobile); 139/139 pytest.

### Research evaluation round (2026-11-13) ✅
Closes the main research gap: the old evidence (4 mapped steps, 2 smells) was a
smoke test. Everything below is reproducible (fixed seeds) and tested.
- **Paraphrase benchmark** (`experiments/paraphrase/`): 124 cases over the 26
  implementations; six methods; bootstrap 95% CIs; cross-validated thresholds.
  Top-1 on reworded steps: exact 1.3%, edit 66.7%, TF-IDF 56.4%, embeddings
  60.3%, combined 59.0%, **Sentence-BERT 88.5%**; orphan AUC up to 0.921.
  Rewordings are AI-drafted → must be reviewed by the team before citing.
- **Deep mapping mode** (Sentence-BERT, optional `requirements-experiments.txt`)
  added to the engine, dashboard and `run_on_project.py`; default threshold 0.40
  from cross-validation (Semantic's 0.50 confirmed the same way). Weak-mapping
  line is now threshold + 0.15 for every mode (unchanged 0.65 for the classic
  modes). Existing modes' results unchanged (Fast 45/207, Semantic 114/207);
  Deep maps 122/207 on the fixture corpus, 18/18 on python-selenium.
- **Two-annotator study** (`experiments/annotation/`): 400 steps sampled across
  five projects, blind labelling workbooks with smell codes and an
  implementation drop-down, Cohen's kappa (added to `evaluation.py`),
  adjudication sheet, per-type P/R/F1 with and without the fixture corpus.
  **Needs two people to label.**
- `evaluation.py` now labels its own output as a smoke test.
- `docs/THREATS_TO_VALIDITY.md` draft.
- **Corrections:** the "150k-pair scale guard" claimed earlier never existed in
  code (mapping works row by row, so memory stays small) — claim removed. The
  catalog has 64 rule-based smell types; an earlier review's "about 47" was an
  undercount.
- 9 new tests (`tests/test_experiments.py`): **148/148 pass**.

### Precision fixes (2026-11-14) ✅
A single-reviewer check of the 415 findings on the example specs put precision
at 60.7% when debatable warnings count as wrong: three rules raised most of the
debatable ones and nine raised most of the false alarms. All twelve were
narrowed; none was removed (Insufficient Waits and Missing Assertions are
Table 1.1 smells). Objective, catalogue and mapping are unchanged.
- **Conditional Steps:** "check/test/verify if …" and a lone "If X contains Y"
  are checks, not branches.
- **Hard-Coded Named Entity:** NER uses `en_core_web_md` when installed; ignores
  common words (Complete, Notify), capitalised first words (Console …), UI
  widgets (TextBox, Input Field), non-name shapes and non-English steps.
- **Steps with External Data Sources:** whole words only; "table" removed.
- **External Resource Dependency / Hard-Coded Path:** real path shapes only
  (`documents/minute`, `3/7` are prose); relative paths captured whole.
- **Hard-Coded Data (Numeric):** HTTP status codes in a status/response context
  are expected values; digits inside URLs/paths ignored.
- **Hard-Coded Data (Table):** in a parameter table only secret columns.
- **Steps with SQL Queries:** SELECT … FROM / UPDATE … SET must read as SQL
  (no articles or filler in the column list).
- **Unmaintainable Steps:** `file:///` no longer looks like an xpath.
- **Steps with Mixed Languages:** non-ASCII *letters*, not punctuation.
- **Redesign — Duplicate Step (Cross-File):** reusing the same Gauge step is
  normal; now near-copies (same content words, different step) and repeated
  blocks of 3+ steps. The TF-IDF test also paired "ensure success" / "ensure
  failure" (cosine 0.87).
- **Redesign — Insufficient Waits:** fixed or vague delays ("wait 5 seconds",
  "wait a while", "after 30 seconds") instead of every click without "wait".
  Catches "Wait for the page to load for 999 seconds", which the old rule missed.
- **Redesign — Steps with Missing Assertions:** an action is flagged only when
  no later step in the scenario checks it; context/teardown steps and one-step
  scenarios excluded; scenarios with no check at all stay with
  Missing Assertion (Scenario).
- **Recall gaps closed:** "Continue", "Proceed", "Use rows" (Non-descriptive
  Step Names); "***** text" (Invalid Gauge Syntax).
- **Dashboard:** findings tile also shows distinct places (spec lines); Deep
  mode is the default when installed (also in `run_on_project.py`); smell and
  glossary texts updated.
- **Results:** example specs 415 → **290** findings (186 → 124 places; same 4
  specs clean); real projects 2,541 → **1,580** (Duplicate 819 → 159, Waits
  106 → 0, Missing Assertions 118 → 23). Indicative strict precision on the
  example specs ≈ 93% (270 of 290; the 219 findings of unchanged rules keep
  their earlier labels, the 71 of changed rules were re-reviewed). Optimistic:
  the fixes were designed on these specs — Experiment 2 is the fair test.
- **Annotation study:** workbooks regenerated (same seed, same 400 steps) so
  descriptions match the frozen rules; Missing Assertions left the single-step
  code list (now 34 codes) because it depends on later steps.
- 67 new tests (`tests/test_precision_fixes.py`, two per fix); one old test
  updated to the new duplicate definition: **215/215 pass**.
- *Correction (2026-11-15):* the ≈93% above was a single-reviewer estimate on
  the design corpus. Measured independently (next section) precision on real
  steps was 0.51 before the next round of fixes and 0.755 after.

### Experiment 2 without human annotators (2026-11-15) ✅
No human annotators were available, so Experiment 2 was run with LLM agents in
two rounds (`experiments/results/EXPERIMENT2_SUMMARY.md`).
- **Design:** two blind annotator agents (Claude Opus / Claude Sonnet) label
  400 steps from definitions only; a third blind agent adjudicates; the
  existing scorer computes kappa and grades the tool. A seeded benchmark of
  244 cases per round is written from the definitions by an agent that never
  saw the detector, and locked by SHA-256 before scoring.
- **Development round** (old rules): κ 0.525; real steps P 0.510 / R 0.679 /
  F1 0.583; seeded F1 0.656. Biggest error sources: Unclear Assertions
  (37 FP, 0 TP), Hard-Coded Data (46 FP), Long Step Name, Multiple Actions.
- **Rule fixes from development errors only** (`tests/test_dev_round_fixes.py`,
  87 tests): Unclear Assertions redesigned (a check is clear when it states an
  expectation, a bare outcome or a table follows; vague outcomes and bare
  verbs are unclear); Hard-Coded Data judges the value (URL, e-mail, path,
  ID, date, password) or a preceding credential word instead of ~30 context
  words; Long Step Name ignores quoted data; Multiple Actions skips copular
  pairs and "and ensure success", adds ", then" and two-sentence steps;
  negations, Incorrect Assertions, Verbose, Complicated, External Data
  Sources, Ambiguous Keywords, Untestable, Loops, Formatting, UI widgets
  (Text Box, Combo Box, Drop down ...), Non-descriptive, Unclear Setup, Waits
  (number words, parameters), UI Assertions, Side Effects, Unmaintainable
  (CSS selectors, coordinates), Invalid Gauge Syntax (double marker, heading
  in step, open quote) and quoted person names. Rules then frozen
  (`results/rules_frozen_for_heldout.txt`).
- **Held-out round** (400 new steps, new agents, frozen rules): κ 0.555;
  real steps **P 0.755 / R 0.659 / F1 0.704**; real projects only F1 0.699;
  unseen wording F1 0.719; seeded **F1 0.796** (121/136 planted smells, 3/40
  clean steps flagged). Mapping vs annotators: Fast 77.6%, Semantic 67.1%,
  Deep 72.9%. NFR-002 (F1 ≥ 0.80) not met.
- **Effect on outputs:** example specs 290 → **263** findings (125 places, same
  4 specs clean); real projects 1,580 → **831** (gauge-tests 1,188 → 457).
- **308/308 tests pass.**

## What's left (running list)
- **Nothing required.** Optional polish if you want it later:
  (a) wire these endpoints into the dashboard frontend tabs (`app.js`) so the
  traceability/segments/history render visually; (b) expand the ground-truth set
  to the activeadmin specs for fuller real-world F1; (c) add concepts (`.cpt`) as
  mapping targets to raise legitimate coverage; (d) swap TF-IDF stopwords for the
  literal NLTK list if a reviewer insists.
- Later: wire `gauge_parser.py` as the single source of truth for spec parsing
  (currently `smell_analysis.py` has its own regex parser; deferred to avoid
  scope creep — flagged, not yet done).
