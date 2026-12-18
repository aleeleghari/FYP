# Internal Audit Report

Internal audit of the BDD test-smell detection project (pre-external-testing).
Scope: correctness, detection quality, architecture, UI/UX, code quality.
Guiding principle: **maximize accuracy/precision while preserving the 122
passing tests and the working demo.** High-value, low-risk fixes were
implemented; larger/riskier changes are recommended, not force-applied.

---

## 1. Smell mapping verification

**Implemented (correctly mapped):** ~63 specification-level smell types + 3
mapping-level smells, all wired into `analyze_text()` / `mapping_smells.py` and
emitted with type, line, severity, and fix text. The paper's Table 1.1 entries
are now all present (SQL, Side Effects, Unmaintainable, Hard-to-Understand,
Unnecessary Negations, UI Assertions, Unclear Setup, External Dependencies) plus
the NER-based Hard-Coded Named Entity.

**Weak / overlapping mappings found:**
- **Rule collision (FIXED):** `should/could/might/may` and `when` were in
  `CONDITIONAL_RE`, so a single word fired *both* "Ambiguous Step" and
  "Conditional Steps", and every `When` step false-fired. Narrowed to genuine
  conditionals (`if/unless/otherwise/in case/depending on`).
- **Multi-lens overlap (by design, but inflates counts):** a bare UI action such
  as `* Click the login button` fires **UI Element Dependency + Insufficient
  Waits + Steps with Missing Assertions** simultaneously. Each is individually
  defensible, but the three-for-one inflates totals. *Recommendation:* group
  related smells per step in the UI, or add a "primary smell" ranking.
- **Content overlap:** `External Resource Dependency` vs `Hard-Coded URL/Path`
  (same table URL), and `Steps with External Data Sources` vs `Steps with
  External Dependencies`. Not wrong, occasionally redundant.
- **Negation overlap:** `Misleading Step Definitions` and `Unnecessary
  Negations` can both fire on a short negated step.

**Missing:** none outstanding against the paper. (`Unclear Setup Steps` is
implemented and unit-tested but currently 0 hits on this dataset — no vague setup
steps exist here.)

---

## 2. Detection-logic review (per-detector FP / FN)

**Highest false-positive risks:**
| Detector | Issue | Action |
|---|---|---|
| Conditional Steps | `when/should/could/might/may` over-fired | **Fixed** (narrowed regex). |
| Hard-Coded Named Entity | small spaCy model mislabels ordinary words (PRODUCT/FAC/NORP) | **Fixed** (restricted to PERSON/ORG/GPE). |
| Hard-Coded Data (Numeric) | flags any number >10, incl. HTTP codes (200/404) | *Recommend* an optional context requirement / status-code allowlist (config flag) — not applied to avoid reducing recall. |
| Ambiguous Step | `should/could` flag normal assertions ("should be 5") | *Recommend* moving modal verbs out of the ambiguity list; kept for now (behaviour-preserving). |
| Duplicate Step (Cross-File) | generic steps ("Log out") flagged across files | Arguably correct; *recommend* a min-length / stop-step filter. |

**False-negative risks:**
| Detector | Gap | Action |
|---|---|---|
| Steps with Missing Assertions | `action_words` list is narrow (misses add/go/log/open) | *Recommend* widening the verb list. |
| Unclear Assertions | `is/are/be` count as comparators, so "verify the page is shown" is not flagged | *Recommend* distinguishing copula from real comparators. |

**Verdict:** detection logic is sound and rule-based (transparent, maintainable).
The two clear precision bugs were fixed; the rest are tunable trade-offs, best
exposed as configuration rather than hard-coded (see §6).

---

## 3. Pipeline quality (accuracy / precision / performance / scalability)

- **Precision:** improved (422 → 412 smells; removed false positives with no
  loss of true detections; all tests green).
- **Performance — two spaCy parses per step.** `is_multiple_actions_step()` and
  `find_hardcoded_named_entities()` each call `nlp()` on every step (≈2×
  spaCy work). Fine now (~seconds) but matters when scanning many external repos.
  *Recommend:* parse each step once and reuse the `Doc`.
- **Performance — mapping recompute.** `mapping_engine.map_project()` refits
  TF-IDF and re-extracts features on every call, and `/api/traceability`
  recomputes the whole matrix per request. *Recommend:* cache by file content
  hash.
- **Performance — spaCy reload.** `app.py` runs `smell_analysis.py` as a
  subprocess, reloading the spaCy model each analysis (~2 s startup). *Recommend:*
  run detection in-process or memoize the model.
- **Scalability:** the detectors are O(steps); the cross-file duplicate check is
  O(steps²) via TF-IDF cosine — acceptable for hundreds of steps, worth watching
  for very large corpora.

---

## 4. Architecture review

**Strengths:** clean phase separation (Phase 1 detection vs Phase 2 mapping),
one module per concern, dependency-light shared foundation (`gauge_parser`,
`nlp_preprocessor`), graceful fallbacks, and now a single `severity.py` source of
truth.

**Main issue — two spec parsers.** `gauge_parser.py` (Phase 2) and
`smell_analysis.py` (its own regex parsing, Phase 1) both parse spec structure.
They agree today but can drift. *Recommend* (deferred as risky): make
`smell_analysis` consume `gauge_parser` as the single parser. Not done now
because it touches the most heavily-tested module.

**Other:** `report_generator` and `export_reports` overlap in purpose (report
building); could be merged. Naming is consistent and readable.

---

## 5. UI/UX review

**Present and working:** login, KPI cards, results table with filters, analytics
charts, spec upload, Traceability tab (KPIs + segment doughnut + table), History
tab (+ trend pill), Reports (PDF/CSV/Excel/Markdown/HTML), admin panel. Loading
spinners, empty-state messages, and error rows exist in most views.

**Findings / recommendations (not yet implemented — UI overhaul is out of this
audit's low-risk scope):**
- **Severity is now in the JSON but not shown in the results UI.** High-value,
  low-effort: colour smell rows by severity in the Results/details modal.
- **Dark mode** doesn't style the new Traceability/History chips/badges.
- **CDN dependency:** Chart.js / Font Awesome / fonts load from CDNs — the demo
  needs internet, or vendor them locally (offline safety).
- **Traceability run** has no progress indicator for the slower "combined"
  (embeddings) mode beyond the table spinner.
- Consistency: the dashboard title still says "Test Execution / Smell analysis";
  could be unified with the new NLP framing.

---

## 6. Recommended features (prioritised, not yet implemented)

1. **Configuration file** for thresholds + per-smell enable/disable + severity
   overrides (turns the FP/FN trade-offs from §2 into user choices). *High value,
   practical.*
2. **Severity colouring + per-severity filter** in the Results UI. *Low effort.*
3. **Batch / multi-project analysis** with a comparison view (natural lead-in to
   the external-repo phase).
4. **Refactoring preview**: show before/after for a suggested fix.
5. **Historical charts**: smells-over-time from `history.json`.
6. **Cohen's Kappa** computation in `evaluation.py` for the (planned) larger
   annotated dataset.

---

## 7. Code-quality review

- **Dead code removed:** the unused `additional_step_smells` /
  `additional_scenario_smells` registry dicts and `analyze_enhanced_specifications()`.
- **Remaining inert code:** `_removed_enhanced_analysis_example()` is a
  docstring-only stub (safe to delete; left to avoid a fragile whitespace edit).
- **Duplication:** several `detect_*` helpers duplicate the `has_*` variants
  actually used by `analyze_text()` (e.g. `detect_ui_element_dependencies` vs
  `has_ui_dependency`); now orphaned after the dict removal. *Recommend*
  consolidating in a follow-up.
- **Deprecation:** `datetime.utcnow()` in `auth.py` (and test token helper) is
  deprecated in Python 3.13 — replace with timezone-aware `datetime.now(UTC)`.
- **Security (pre-existing, unchanged):** plaintext passwords + hardcoded JWT
  secret in `auth.py` — acceptable for an FYP demo, flagged for awareness.

---

## 8. Changes implemented in this audit
1. `CONDITIONAL_RE` narrowed → removed a major false-positive + rule collision.
2. NER labels restricted to PERSON/ORG/GPE → fewer false entity hits.
3. Removed dead registry dicts + `analyze_enhanced_specifications()`.
4. (Earlier this session) centralised severity in `severity.py`.

**Result:** 422 → 412 smells (fewer false positives), **122/122 tests still
passing**, no functionality lost.

---

## 9. Remaining limitations & risks
- Mapping quality on concept-level steps is still fuzzy (expected).
- Evaluation ground truth is small (larger annotated set is the key next step).
- The two-parser duplication and per-step double-spaCy-parse remain (recommended,
  not done — both are behaviour-preserving refactors best done with care).
- No behaviour changed beyond removing false positives; all recommendations in
  §2–§6 that could alter recall or the UI were intentionally **not** auto-applied.

---

## 10. Follow-up optimization pass (implemented after the audit)
The low-risk recommendations were subsequently implemented:
- **Performance:** `lru_cache` spaCy-Doc cache in `smell_analysis.py`
  (no re-parsing repeated steps); traceability result cache in `app.py` keyed by
  a spec/impl file fingerprint — **repeated Run-Mapping: 14.24s → 0.11s (~130×)**.
- **Dead code:** removed 16 orphaned `detect_*` helpers + the obsolete stub
  (-162 lines).
- **UI:** severity badges + severity filter in the Results detail modal;
  full dark-mode coverage of the new components.
- **Code quality:** `datetime.utcnow()` deprecation fixed.
- **Deferred (correctly):** full spec-parser unification — cannot be made both
  behaviour-preserving and low-risk, so left for a dedicated refactor.
- All changes verified: **122/122 tests pass**.
