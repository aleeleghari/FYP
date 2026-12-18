# Validation on Real-World Gauge Projects

Results of running the tool against four unmodified public Gauge repositories
downloaded from GitHub. Everything here is reproducible with
`python run_on_project.py <project>`; the repositories themselves are described
in `../real_projects/README.md` and were not edited.

Latest run: 2026-11-15, after the Experiment 2 development-round fixes
(section 00). Section 0 records the 2026-11-14 run; sections 1–6 record the
first run (2026-09-21) and the defects it exposed; their counts predate later
changes. Reports: `../real_projects/_results/`.

The downloaded projects live in `../real_projects/` — **beside** this project, not
inside it. Gauge scans a project's whole tree for `.cpt` concept files, so a
downloaded Gauge project kept inside `BDD_Testing/` collides with our own
concepts ("Duplicate concept definition") and breaks `gauge run` and editor
go-to-definition. That was itself one of the findings of this exercise.

---

## 00. Re-run after the Experiment 2 development-round fixes (2026-11-15)

About twenty rules were fixed using the errors of the Experiment 2
development round (`experiments/results/EXPERIMENT2_SUMMARY.md`); a held-out
round then measured precision 0.755 / recall 0.659 / F1 0.704 on real steps.
The same four repositories, unmodified:

| Repository | Specs | Smells 2026-11-14 | Smells now |
|---|---:|---:|---:|
| getgauge/gauge-tests | 52 | 1,188 | **457** |
| getgauge/taiko | 15 | 332 | **324** |
| getgauge-examples/python-selenium | 3 | 30 | **25** |
| getgauge-examples/java-maven-selenium | 3 | 30 | **25** |
| **Total** | **73** | **1,580** | **831** |

35 smell types fire. Largest changes: Unclear Assertions 223 → 17 (checks
that state an expectation, a bare outcome or a following table are no longer
flagged), Hard-Coded Data 424 → 111 (expected console messages, UI labels and
typed text are ordinary Gauge arguments), Long Step Name 128 → 6 (quoted data
no longer counts as wording), Multiple Actions 124 → 15 ("Execute ... and
ensure success"), Unnecessary Negations 43 → 0 ("does not exist" is the
expected result). Increases: UI Element Dependency 51 → 91 (two-word widget
names such as "Text Box", "Drop down") and Unmaintainable Steps 0 → 26 (CSS
selectors such as "#myDIV", screen coordinates, pixel scrolling in taiko).
python-selenium is still mapped 18/18.

## 0. Re-run after the precision fixes (2026-11-14)

Twelve rules were narrowed and two widened (see `PROGRESS.md`, "Precision
fixes"). The same four repositories, unmodified:

| Repository | Specs | Steps | Smells before | Smells after |
|---|---:|---:|---:|---:|
| getgauge/gauge-tests | 52 | 984 | 1,800 | **1,188** |
| getgauge/taiko | 15 | 301 | 685 | **332** |
| getgauge-examples/python-selenium | 3 | 18 | 28 | **30** |
| getgauge-examples/java-maven-selenium | 3 | 17 | 28 | **30** |
| **Total** | **73** | **1,320** | **2,541** | **1,580** |

36 smell types fire (38 before). Where the removed findings came from:

| Rule | Before | After | Why |
|---|---:|---:|---|
| Duplicate Step (Cross-File) | 819 | 159 | Calling the same step from several specs is normal Gauge reuse; only near-copies and repeated 3+-step blocks remain |
| Insufficient Waits | 106 | 0 | Every click/submit without the word "wait" was flagged; now only fixed or vague delays, and these repositories contain none |
| Steps with Missing Assertions | 118 | 23 | Now an action counts only if no later step checks it; context and teardown steps excluded |
| Steps with External Data Sources | 64 | 17 | "table" (a Gauge data table) and substrings such as "datatable" no longer match |
| Hard-Coded Named Entity | 47 | 8 | "Rerun", "Format", "abc", "TextBox", "Input Field", tag expressions were labelled as people or organisations. The medium model also finds a real one the small model missed: the customer name "ScroogeMcduck" (3 steps each in python-selenium and java-maven-selenium, hence 28 → 30 there) |
| Conditional Steps | 4 | 0 | "check if …" / "If X contains Y" are checks |
| External Resource Dependency, Hard-Coded Path | 62 | 52 | Paths are now captured whole (`test/java/impls` instead of `/java/impls`); one-slash prose is no longer a path |

The 18 python-selenium steps are still all mapped correctly (now in Deep mode,
which is the default when Sentence-BERT is installed).

The most frequent types are now Hard-Coded Data (424), Unclear Assertions
(223), Duplicate Step (Cross-File) (159), Long Step Name (128), Multiple
Actions per Step (124) and Assertion Roulette (91).

## 1. Corpus

| Repository | Impl language | Specs | Steps | Smells found |
|---|---|---:|---:|---:|
| getgauge/gauge-tests | Java | 49 | 926 | 1420 |
| getgauge/taiko | JavaScript | 15 | 301 | 642 |
| getgauge-examples/python-selenium | **Python** | 3 | 18 | 28 |
| getgauge-examples/java-maven-selenium | Java | 3 | 17 | 28 |
| **Total** | — | **70** | **1262** | **2118** |

**0 parse failures. 0 stepless specifications.** Every spec in every repository
produced structure, including Gauge's own suite with its concepts, data tables,
teardown blocks, tags and table parameters.

Phase 2 on python-selenium: **18/18 steps mapped, 100% coverage, 0 orphaned.**

Phase 1 (detection) is language-agnostic because `.spec` files are Markdown, so
it ran on all four. Phase 2 (NLP mapping) requires Python `@step`
implementations and therefore applies to python-selenium only — a scoped
limitation, not a failure: the tool reports it explicitly rather than guessing.

## 2. Phase 1 — specification smell detection

**38 distinct smell types** fired across the real corpus (2118 detections):

| Count | Smell |
|---:|---|
| 471 | Duplicate Step (Cross-File) |
| 411 | Hard-Coded Data |
| 209 | Unclear Assertions |
| 125 | Long Step Name |
| 118 | Multiple Actions per Step |
| 118 | Steps with Missing Assertions |
| 106 | Insufficient Waits |
| 85 | Assertion Roulette |
| 64 | Steps with External Data Sources |
| 56 | Duplicate Step (Within Scenario) |
| 51 | UI Element Dependency |
| 47 | Hard-Coded Named Entity |
| 40 | Unnecessary Negations |

No single smell type dominates, and the distribution is led by categories that
are individually explainable on inspection (quoted credentials and URLs, genuine
repeated steps, multi-clause steps). The heaviest files are Gauge's own
`advanced_topics/rerun/rerun_last.spec` (107) and
`advanced_topics/rerun/rerun_failed_specs.spec` (84) — specs that deliberately
exercise failure and rerun behaviour, so dense hard-coded data there is expected.

## 3. Phase 2 — NLP mapping (python-selenium)

Using the `combined` representation (300-d embeddings + TF-IDF):

| Metric | Value |
|---|---|
| Spec steps analysed | 18 |
| Mapped / orphaned | 18 / 0 |
| **Mapping coverage** | **100%** |
| Unmapped implementations | 0 |
| Segments | 16 User Action, 2 System Response |
| Mapping smells | none |

Concept resolution is doing real work here: most mapped steps resolve to a Gauge
**concept** rather than directly to an `@step`, which is exactly how this project
is layered (spec → concept → implementation). Every spec step in this repository
does have a correct implementation, so 100% is the right answer, and every link
is the correct one on inspection.

### Argument abstraction (fix #6 below)

Reaching 100% required fixing a preprocessing defect that real data exposed.
Before it, this step mapped to the wrong implementation:

```
Log in with customer name "ScroogeMcduck" and "password"  ->  logOutTheCustomer (0.66)
```

The correct target — the concept `Log in with customer name <name> and <password>`
— scored only 0.55. The cause was that argument **values** were vectorized as
content words: `"ScroogeMcduck"` became an out-of-vocabulary token while the
concept carried `<name>`, so two steps Gauge considers identical had different
vectors, and the shorter unrelated `Log out the customer` won on cosine.

A BDD step's identity is its *template*; the arguments are data. Stripping them
from both sides before vectorization makes the same step compare as the same
step. It maps correctly at 1.00 now.

This does **not** reduce the method to string matching: on this project's own
corpus, **71% of all mappings still join steps whose wording differs from their
target** and therefore depend on the NLP similarity — e.g.
`Verify cart contains <product>` → `Cart now contains <itemCount> number of items`,
and `Login with username <username> and password <password>` →
`Login as name <name> and <password>`.

## 4. Bugs the real data exposed

Five defects that the hand-written fixture corpus could not surface, because
they only appear at real-world scale, nesting, or architecture. All were fixed
and all 127 tests still pass.

| # | Bug | Why the fixtures hid it | Effect of the fix |
|---|---|---|---|
| 1 | **Cross-file duplicate detection emitted one row per matching *pair*** and its input was the accumulated smell rows, so a step with several smells was counted several times | The fixture corpus is small and flat, so the quadratic growth stayed invisible | gauge-tests: 299 genuinely duplicated step occurrences had produced **7634 rows (25x inflation, 88% of all output)**. Now one row per occurrence: total **8696 → 1420** |
| 2 | **Specs were identified by basename**, so nested specs with repeated names collapsed into one entry | The project's own `specs/` folder is flat, so basename and relative path are identical | gauge-tests has **four** different `validation.spec` files; they now appear separately with correct attribution |
| 3 | **`_build_dashboard_entry` could not locate nested specs** (`join(specs_root, basename)` does not resolve), leaving spec content empty | Same flat-folder blind spot | **45 of 46** gauge-tests specs had empty content in the dashboard; now **0** |
| 4 | **`/api/specs` used non-recursive `glob`**, and `/api/specs/<name>/content` stripped directories with `basename()` | Flat folder again | gauge-tests listed **1 of 49** specs; now all 49, and nested specs open. Path-traversal protection was replaced with an explicit containment check and re-tested |
| 5 | **Implementations invoked only through a concept were reported as dead code** | The fixture specs call implementations fairly directly | python-selenium: **13 of 13** implementations were flagged "Unmapped Step Implementation"; now **2**. Concept sub-steps are matched using Gauge's own step-identity rule (arguments replaced by placeholders) |

| 6 | **Argument values were vectorized as content words**, so a step written with literals (`"ScroogeMcduck"`) did not match the same step written with parameters (`<name>`) | The fixture specs and their implementations tend to use the *same* form, so the mismatch rarely arose | python-selenium coverage **94.4% → 100%**, and the mis-mapped login step now resolves correctly at 1.00 |

A seventh issue was fixed while making the demo possible: the dashboard's results
file and mapping root were hard-coded to this project, so pointing it at another
project silently showed this project's own results.

### A regression caught by the test suite

The first attempt at fix #6 replaced each argument with a shared `<arg>`
placeholder. That was worse than the disease: the placeholder occurs in every
parameterized step, so it inflated similarity between unrelated ones —
`Sum of <arg> and <arg> is <arg>` scored 0.81 against
`Multiply <arg> and <arg> to get <arg>` on placeholder overlap alone, and
`Execute with <arg> <arg> <arg> <arg> <arg>` claimed `subtract`. It also silently
destroyed the deliberate "`multiply` is unmapped" demonstration case, which is
exactly what `test_real_project_reports_unmapped_impls` exists to protect — the
test failed and caught it.

Removing arguments instead of substituting them leaves the verbs and nouns
(sum / add / multiply) to decide. `Sum of <a> and <b> is <c>` now scores 0.41 and
is correctly reported as an **Orphaned Step**, because this project has no "Sum"
implementation.

### What was deliberately *not* changed

Fix #5 uses exact Gauge step-identity matching, but **only** to answer the
factual question "is this implementation ever invoked?". The core spec→
implementation mapping remains NLP similarity — that is the research
contribution, and replacing it with exact matching would hollow it out. The
distinction matters: dead-code detection is a graph fact; mapping is the
inference under study.

Detector thresholds and smell definitions were also left alone. Fix #1 changed
how a finding is *reported* (once per step, not once per pair), not what counts
as a duplicate.

## 5. Effect on this project's own reported numbers

| Measure | Before | After |
|---|---:|---:|
| Detections on `specs/` | 395 | **362** |
| Mapping coverage on `specs/` | 47.3% | **54.6%** |
| Unmapped implementations on `specs/` | 7 | **1** (`multiply`, as intended) |
| Tests passing | 127 | **127** |
| Mapping accuracy (NFR-001, target ≥85%) | 100% | **100%** |
| Smell F1 (NFR-002, target ≥0.80) | 1.00 | **1.00** |

The 33-detection reduction is entirely the cross-file duplicate de-duplication
(fix #1) — the same finding reported once instead of once per pair. The coverage
rise comes from fixes #5 and #6: steps written with literal arguments now match
their parameterized implementations, and concept-mediated steps resolve. 94 steps
in `specs/` remain **correctly** orphaned, because the fixture specs are a
smell-detection corpus with no implementations behind most of their steps.

Note that **412**, quoted in earlier sections of `PROGRESS.md` and
`AUDIT_REPORT.md`, is stale: it predates the external-validation precision
fixes. The pre-change figure measured on the current code is 395.

## 6. Assessment

Phase 1 is **validated on real data**: 70 real specifications across three
implementation languages, zero parse failures, 38 smell types firing, and a
distribution dominated by defensible findings after the precision fix.

Phase 2 **maps a real Python Gauge project completely**: 18/18 steps, 100%
coverage, every link correct on inspection, with concept resolution and argument
abstraction both doing necessary work. It still reports its own uncertainty
(similarity plus confidence) where surface similarity is not enough, and 71% of
mappings on the fixture corpus join steps whose wording differs — the NLP
similarity, not string equality, is what places them.

The most valuable outcome is methodological: running on real projects exposed
five defects that a hand-built corpus structurally could not, four of them
caused by the same hidden assumption — that specs live in one flat folder with
unique names. Real Gauge projects nest and reuse names, and real Gauge
architecture reaches implementations through concepts.
