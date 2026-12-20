# Smell Detection Testing Guide

Reference doc for testing the BDD test-smell detector (`smell_analysis.py` +
dashboard). Use Section 2 whenever you need to check "does the tool actually
catch X" — it has a minimal, verified trigger example for every smell type.

Last full test pass: 2026-07-21. All 55 active smell types verified firing
correctly; 21 real bugs/gaps/features found and fixed (see Section 4).

---

## 0. CSV upload feature

Both `user` and `admin` accounts can upload a `.csv` (or `.spec`) file
straight from the dashboard: **Specs** tab → "Upload a spec file" card. It's
saved into `specs/`, analyzed immediately, and the result (status + smell
count) shows inline with a "View details" button.

**CSV schema** for full detection coverage — columns (case-insensitive,
order doesn't matter):
- `step` (required — also accepts `step_text`, `steps`, `action`, `test_step`)
- `scenario` (optional — groups rows; defaults to one shared "CSV Scenario")
- `tags` (optional — only read on the first row of each scenario group)

With a `step` column present, each row gets the **same 54-type detector
coverage a `.spec` file line gets** (see `analyze_csv_rows()` in
`smell_analysis.py`) — not just the old external-resource-only check. CSVs
without a recognizable step column still get the original generic scan
(flags hardcoded URLs/paths anywhere in the row).

Row numbers in results match what you'd see opening the CSV in Excel
(header = row 1, first data row = row 2).

A ready-to-use example with deliberately-planted smells:
**`sample_spec_data.csv`** (project root) — see Section 7 for exactly what's
in it and the measured precision/recall against it.

---

## 1. How to test

**Run detection once and inspect results:**
```bash
python smell_analysis.py          # writes smell_report.csv + test_results.json
```

**Safe recipe for testing a specific smell without touching real fixtures:**
1. Create a throwaway file, e.g. `specs/_test_scratch.spec` (the `_test_` prefix
   makes it obvious it's temporary).
2. Put in the minimal trigger snippet from Section 2 below.
3. Run `python smell_analysis.py`.
4. Check the result:
   ```bash
   python -c "
   import json
   d = json.load(open('test_results.json', encoding='utf-8'))
   t = [x for x in d['tests'] if x['name']=='_test_scratch.spec'][0]
   for s in t['smellDetails']:
       print(s['type'], '| line', s['line'], '|', s['detail'])
   "
   ```
5. **Delete the file** (`rm specs/_test_scratch.spec`) and re-run
   `python smell_analysis.py` once more so `test_results.json` reflects your
   real specs again before starting the dashboard.

**Never edit `qa_*.spec` fixtures in place for ad-hoc testing** — they're
deliberately-designed edge cases other tests may rely on. Add a new `_test_*`
file instead, or if you do need to edit an existing file temporarily, back it
up first (`cp specs/foo.spec /tmp/foo.spec.bak`) and restore it after.

**Full environment note:** `.venv` and `.venv-1` in this project are broken
(built on a different machine). Use `.venv-test` — it has every dependency
installed and working, including spaCy 3.4.4 + `en_core_web_sm` (see
`requirements.txt` for the exact install command; spaCy needs
`--only-binary=:all:` on Python 3.8 or it tries to compile from source and
fails without a C++ toolchain).

---

## 2. Full smell catalog — one trigger example per type

54 active types (3 more — `Missing Tags`, `No Scenario Description`,
`Hard-Coded Data (Table Numeric)` — exist in code but are disabled by default
via config flags in `smell_analysis.py` to reduce noise; flip
`ENABLE_MISSING_TAGS` / `ENABLE_NO_SCENARIO_DESCRIPTION` /
`FLAG_NUMERIC_IN_TABLES` to `True` to test them).

### Hardcoded / sensitive data

| Type | Minimal trigger |
|---|---|
| Hard-Coded Data | `* Log in with password "hunter2"` — a quoted value after a credential word (password, token, username, log in, card number, CVV, e-mail ...), or a value that is itself sensitive: URL or domain, e-mail, file path, ID-like code (`PROD_12345`, `INV-2024`), four or more digits in a row, a date, a password-like value. Not flagged (2026-11-15): ordinary Gauge arguments such as expected messages, labels and typed text (`* Console should contain "Successfully generated"`, `* Write "Gopher" into Text Box "Username"`). |
| Hard-Coded Data (Numeric) | `* Wait for 45 seconds before continuing` (numeric literal >10, not inside a URL/path). An HTTP status code (100-599) in a step about a status/response/code (`* Assert the response status code is 200`) is the expected value, not a magic number, and is not flagged. |
| Hard-Coded Data (Table) | A table column named `password`/`email`/`token`/etc. (matches the same context-word list as `Hard-Coded Data`) with a non-empty, non-placeholder cell value, e.g. `\|username\|password\|` header with `\|alice\|secret123\|` below it. In a **parameter table** (the table feeds a step's `<params>`, the recommended place for test data) only secret columns — password, token, API key, secret, credential, PIN — are flagged: a literal secret is still a secret in source, but a file name or user name there is the fix, not the smell. |
| Hard-Coded Path | Inside a **table cell**: `\| C:\configs\legacy\settings.ini \|` |
| Hard-Coded URL | Inside a **table cell**: `\| https://example.com/api \|` |
| Magic Value (Email) | `* Notify admin@example.com when done` (unquoted email); also fires for an email-shaped value in **any table cell**, regardless of column name |
| External Resource Dependency | `* Call https://internal-api.example.com/v1/users`. Paths must have a real path shape — `C:\…`, `/tmp/export/x.csv`, `/orders.csv`, `test/java/impls`, `specs/example.spec` — so a slash in prose (`1000 documents/minute`, `3/7 nodes`, `and/or`) is not a path. |

### Step clarity & assertions

| Type | Minimal trigger |
|---|---|
| Ambiguous Step | `* Log in with some credentials` |
| Ambiguous Step (Table Row) | A table cell that holds only a vague word: `\| pen \| maybe \|` (table must NOT immediately follow a parameterized step). Other cell wording is test data and is not judged |
| Assertion Roulette | Scenario with 4+ steps like `* Verify a is shown`, `* Verify b is shown`, ... |
| Conditional Steps | `* If the user is logged in, redirect to dashboard`. Not flagged: a yes/no check — `* Check if the user is logged in`, `* Test if "<x>" divide by "<y>" works`, or `* If "<haystack>" contains "<needle>"` with no second clause (no comma/then/else/otherwise). |
| Incorrect Assertions | `* Should not fail when retried`, `* Verify the upload raises no error`, `* Verify the import completes without exceptions` — asserting that nothing went wrong |
| Insufficient Waits | `* Wait for the page to load for 999 seconds`, `* Sleep 2000 ms`, `* Sleep for <delaySeconds> seconds`, `* Wait ten seconds`, `* Wait a few seconds`, `* Pause briefly`, `* Check the inbox after 30 seconds` — a fixed or vague delay instead of waiting for a condition. A plain `* Click submit` is **not** flagged (waiting belongs in the step implementation). |
| Missing Assertion (Scenario) | Scenario with 4+ steps, none containing verify/check/assert/should/... |
| Multiple Actions per Step | `* Click login and then verify the dashboard appears`, `* Search for hotels, then reserve one`, `* Place order for "X". The cart should now contain "1" items`. Not flagged: two copular checks (`* Assert width is "375" and height is "667"`) or an action plus a bare outcome (`* Execute the spec and ensure success`). |
| Steps with Missing Assertions | Scenario `* Verify the cart has 2 items` then `* Submit the order` — an action step whose result no **later** step in the scenario checks. Not flagged: an action followed by a check, a step that states its result (`to get <result>`), a one-step scenario, Gauge context and teardown steps, or a scenario with no check at all (that is `Missing Assertion (Scenario)`). |
| Unclear Assertions | `* Validate the search results for <city>` (a check that only names what to look at), `* Verify the login works` (vague outcome: works, correctly, properly, as expected), `* Assert Exists` (nothing after the verb). Not flagged: a check that states an expectation (`* Verify the order <id> has status <status>`, `* Check if alert was accepted`), a bare outcome (`* ... and ensure success`) or a check continued in a table (`* verify statistics in html with` + table, `<table:...>`). |
| Untestable Steps | `* The page usually loads within a few seconds` (also often, frequently, rarely, seldom) |
| UI Element Dependency | `* Click the checkout button`; two-word widgets too: Text Box, Text Area, Combo Box, Drop down, Check Box, file field, input field |
| Steps with Ambiguous Keywords | `* Select the appropriate option from various choices` (also numerous, a number of, lots of, enough) |
| Steps with External Data Sources | `* Fetch the record from the database` (whole words: database, db, api, spreadsheet, data feed, web service; csv/json/xml only when the step reads from the file, e.g. `Load the customers from the CSV file`; ignored inside quoted values, URLs and paths, and in "API key"). "table" is not a keyword — in a Gauge spec it means the spec's own data table. |

### Duplication & redundancy

| Type | Minimal trigger |
|---|---|
| Duplicate Scenario | Two `## Same Title` headings in one file |
| Duplicate Step (Within Scenario) | Same step text repeated twice in one scenario |
| Duplicate Step (Cross-File) | Across two different `.spec` files: a **near-copy** (`* Submit order` / `* Submit the order` — a different Gauge step with the same content words and argument count), or a **repeated block** of 3+ consecutive steps (reported once, on the block's first step). Calling the same step from several specs (`* Log in as "alice"` / `* Log in as "bob"`) is ordinary reuse and is not flagged. |
| Duplicate Tags | `tags: smoke, smoke` |
| Redundant Preconditions | The first 2+ steps are identical in every scenario of a spec, or one scenario has 2+ `Given`/`Assume`/`Precondition` steps |
| Repetitive Steps | Three steps in a row that differ only in values: `* Add "pen"`, `* Add "ink"`, `* Add "pad"` |

### Tables & parameters

| Type | Minimal trigger |
|---|---|
| Malformed Table | Table header row with no separator (`\|---\|`) row underneath |
| Inconsistent Columns | A data row with a different cell count than the header |
| Inconsistent Data Type | Numeric column (e.g. `a=100, c=300`) with one text value mixed in (`b=two`); **or** a `name`/`username`/`first_name`-style column holding a purely numeric value (e.g. `username=234456`) |
| Empty Table Cell | `\| 50 \|  \| 150 \|` (blank cell) |
| Empty Data Table | Table with header + separator but zero data rows |
| Large Data Table | Table with 15+ data rows |
| Missing Parameter | `* Do <a> <b>` followed by a table whose header doesn't include `a` or `b` |
| Invalid Placeholder | `* Use <<double>> brackets` |
| Excessive Parameters | `* Combine <a> <b> <c> <d> <e> <f>` (6+ params) |

### Size & complexity

| Type | Minimal trigger |
|---|---|
| Long Step Name | Any single step line over 120 characters |
| Long Scenario | Scenario whose steps total more than 200 words |
| Long Scenario (Step Count) | Scenario with 10+ steps |
| Overly Large Specification | File with 40+ total steps |
| Complicated Step Definitions | `* Calculate and process the algorithm results across all customer records in the system` (complexity word + >10 words) |
| Steps with Overly Complex Logic | `* This algorithm uses a sophisticated and intricate calculation process` (complexity word + >8 words) |
| Steps with Complex Loops | `* Loop through each record and repeat until finished` |
| Verbose Step Definitions | `* In order to complete checkout, because the cart requires validation, submit the form` (>15 words + explanatory phrase) |
| Verbose Scenario Names | Scenario title with more than 12 words |

### Structural / housekeeping

| Type | Minimal trigger |
|---|---|
| Empty Scenario | `## Some Scenario` heading followed immediately by another heading (no steps) |
| Empty Step Definitions | `* ` (asterisk, trailing space, no text) |
| Empty Tags | `tags: smoke,` (trailing comma → empty entry) |
| Inconsistent Naming | Scenario titled `test`, `foo`, `sample`, etc., or under 3 characters |
| Non-descriptive Step Names | `* Do it` (vague verb in first 3 words + <4 words total), or a one/two-word step that is only a vague verb: `* Continue`, `* Proceed`, `* Use rows` |
| Misleading Step Definitions | `* Not helpful` (negation word + <5 words) |
| Deprecated Steps | `* This approach is deprecated and no longer maintained` |
| Steps with Mixed Languages | Step containing letters outside basic ASCII, e.g. `* Vérifier le résultat`. Punctuation such as an em dash or curly quotes is not a language. |
| Steps with Formatting Issues | A step with a double space in the middle: `* Extra  spaces  here` |
| Invalid Gauge Syntax | A file with `* steps` but no `#`/`##` heading anywhere; or a run of stars glued to text (`***** not a step`), but not Markdown bold (`**Note**`) or a rule (`***`) |
| Hard-Coded Named Entity | `* Log in as Barack Obama`, `* Ship the order to London` (spaCy NER, medium model when installed). Ignored: single capitalised first words (`Console should…`), common words (`Complete`, `Notify`), UI widgets (`TextBox`, `Input Field`), non-name shapes (`abc`, `manifest.json`), non-English steps. |
| Steps with SQL Queries | `* Run SELECT name FROM users WHERE id = 5`. English with the same shape (`* Select the appropriate option from various choices`, `* Select country from the dropdown`) is not SQL: real column lists contain no articles or filler words. |

---

## 3. Known limitations (tested and documented, not bugs)

- **Multi-action detection accuracy** depends on spaCy being installed. With
  real spaCy: verified against dependency parsing. Without it (heuristic
  fallback): measured 6% disagreement rate against spaCy on a 16-sentence
  test set (down from 31% before calibration) — see `_MULTI_ACTION_VERBS` /
  `_MULTI_ACTION_VERB_RE` in `smell_analysis.py`. The one known remaining gap:
  the heuristic can occasionally flag a single compound step (2 action words,
  no real grammatical coordination) that real spaCy wouldn't — an intentional
  tradeoff favoring catching true positives.
- **`External Resource Dependency` and `Hard-Coded URL`/`Hard-Coded Path`**
  can both fire on the same table-cell URL/path — two independently-designed
  detectors legitimately overlapping, not a bug, just occasionally redundant
  in the UI.
- **CSV analysis path** (`analyze_csv_rows`, for `.csv` files dropped in
  `specs/`) is tested for the external-resource-in-a-row case; other smell
  types don't apply to CSV rows by design (only `External Resource
  Dependency` is checked there).
- **Encoding**: UTF-8 (with/without BOM), UTF-16 (LE/BE, with/without BOM),
  UTF-32 (LE/BE), and Latin-1 all verified correct. Encodings with no BOM and
  invalid as both UTF-8 and Latin-1 (essentially none — Latin-1 accepts every
  byte 0-255) aren't a realistic remaining gap.
- **`auth.py`**: functionally verified (login, token, admin/user access
  control all correct) but NOT hardened — passwords are stored in plaintext
  and the JWT secret is a hardcoded string in source. Flagged, not changed,
  since fixing it is an architecture decision (see Section 5).
- **Dashboard frontend**: verified via direct API calls + a Node.js syntax
  check on `app.js`, not by manually clicking through in a real browser (no
  browser automation tool was available in this environment).

---

## 4. Bugs found and fixed (chronological, all verified)

### Correctness (wrong or missing detections)
1. `add_smell()` called with 9 positional args instead of 8 — crashed
   analysis on 5 files with adversarial content (`decentralization.spec`,
   `qa_malformed.spec`, `qa_new_smells.spec`, `qa_table_broken.spec`,
   `qa_table_invalid.spec`).
2. `Inconsistent Data Type` was missing the "single data row, text value
   among numeric siblings" branch (e.g. `a=100, b=two, c=300` in one row) —
   ported the original detector's logic incompletely.
3. `find_setext_headings()` didn't exclude lines already starting with `#`,
   so `# Title` immediately followed by `====` was counted as two
   overlapping scenario boundaries → phantom zero-length scenario.
4. A file's own `# Spec Title` block was flagged as a false "Empty Scenario"
   (it's description prose, not a real scenario).
5. `detect_tag_smells()` scanned **backward** from the heading for `tags:`
   lines; every real spec file in this project puts tags **after** the
   heading — so `Empty Tags`/`Duplicate Tags` never fired on any real
   content until fixed.
6. `detect_steps_with_formatting()` was always called with text already
   `.strip()`'d by `iter_steps()`, so the leading/trailing-whitespace half of
   the check was permanently dead code.
7. `TABLE_SEP_RE` required 2+ columns to recognize a table separator row, so
   single-column tables were invisible to `Ambiguous Step (Table Row)`,
   `External Resource Dependency` (table), and `Multiple Actions per Step`
   (table) — confirmed this affected real fixtures (`qa_new_smells.spec`'s
   "Huge table", one of `smell-free.spec`'s tables).
8. Multi-action heuristic fallback (used when spaCy isn't installed) had an
   incomplete verb vocabulary, no inflection matching (missed "enters" vs
   "enter"), and too strict a threshold — 31% disagreement with real spaCy on
   a calibration set. Expanded vocabulary, added inflection regex, lowered
   threshold from 3 to 2 matches → 6% disagreement.
9. UTF-16/UTF-32 files were silently misread: the UTF-8→Latin-1 fallback
   chain never raises on invalid bytes for Latin-1 (it accepts all 256 byte
   values), so a UTF-16 file decoded as NUL-interleaved garbage that matched
   zero steps/headings — reported as `PASSED, 0 smells` (misleadingly implying
   "clean" instead of "unreadable"). Added BOM sniffing for UTF-8/16/32 in
   both endiannesses via new `read_spec_text()`.
10. `results_to_dashboard()`'s file-preview reader used a different (UTF-8
    only, lossy) decode path than the actual detector, so non-UTF-8 files had
    *correct* smell detection but a *garbled* preview panel in the dashboard.
    Unified both onto the same `read_spec_text()`.

### Non-detection (export, performance, UI)
11. **CSV/Excel formula-injection vulnerability** (CWE-1236) in
    `export_reports.py`: a spec filename or step text starting with `=`, `+`,
    `-`, or `@` was written verbatim into exported CSV/Excel files, which
    Excel interprets as a formula on open — a known code-execution vector via
    DDE formulas in older Excel. Fixed by prefixing a `'` to neutralize it
    (standard OWASP mitigation), in the shared `_safe()` helper.
12. **Excel export was accidentally O(n²)**: `smells_ws.cell(smells_ws.max_row,
    col).border = thin` queried `.max_row` (an O(rows) openpyxl property)
    once per cell inside the row/column loop. Measured 50.4s for 5000 smells;
    fixed by tracking the row index manually → 3.8s (13x faster). Real
    project data (309 smells) exports in 0.23s either way, so this only
    mattered for larger datasets, but it was a genuine landmine.
13. **Dashboard smell-detail color coding was 93% broken**: `app.js`'s
    color-by-type map still used the old `smell_detector_for_tests.py`
    vocabulary (`'Ambiguous Language'`, `'Multiple Actions in Step'`,
    `'Unclear Assertion'`, etc.) from before the merge. Only 3 of 43
    real-content smell types matched, so 40 fell back to generic gray.
    Rebuilt the map with all 54 current type names, grouped by category
    (hardcoded/red, clarity/orange, duplication/purple, tables/blue,
    size/amber, structural/slate).

### CSV-upload feature (found while building it, 2026-07-20)
14. Scenario-/tag-level smells (`Duplicate Tags`, `Long Scenario (Step
    Count)`, etc.) anchor to the synthetic `## heading`/`tags:` line when a
    CSV is converted to spec-text, not a step line. The line-remap only
    covered step lines, so these specific smells reported a meaningless raw
    synthetic-text line number instead of the real CSV row. Fixed by mapping
    the heading/tags lines to the triggering row too.
15. A different bug in the same feature: `Duplicate Scenario` and `Duplicate
    Step (Within Scenario)` embed a line number *inside their message text*
    ("first seen on line N"), not just in the smell's own `line` field. The
    row-level remap didn't touch that embedded number, so it kept pointing
    at the synthetic line instead of the real CSV row of the *original*
    occurrence. Fixed with a second remap pass over `matched_text` for the
    `line N` pattern.

### Dashboard-improvements pass (2026-07-20)
16. `_build_dashboard_entry()` called `datetime.now()` per-entry, but
    `results_to_dashboard()` builds entries in two sequential passes
    (smelly files, then zero-smell files) -- so every clean file got a
    timestamp a few milliseconds *later* than every smelly file from the
    exact same run. Invisible until the "newest analyzed file first" sort
    was added, at which point clean files always floated to the top
    regardless of what was actually just checked. Fixed by computing one
    shared timestamp per full run and passing it to every entry; per-file
    re-analysis still gets its own genuinely fresh timestamp.
17. **Detection gap, not a bug**: `Hard-Coded Data` and `Magic Value
    (Email)` only ever scanned `* step` line text -- table cells were
    completely unchecked for credentials/emails, even though the
    equivalent `Hard-Coded URL`/`Hard-Coded Path` checks already covered
    table cells. A table like `\|username\|password\|` / `\|alice\|secret123\|`
    sailed through with zero detections. Added `Hard-Coded Data (Table)`
    and extended `Magic Value (Email)` to scan table cells too (see
    Section 2). Found on first real use: 15 previously-invisible smells
    surfaced across 4 real files (`CustomerLogout.spec`,
    `decentralization.spec`, `qa_clean.spec`, `qa_large.spec`) the moment
    this shipped -- `qa_clean.spec`'s name now undersells itself; that's
    expected fallout of closing a real gap, the same thing that happened
    when the `TABLE_SEP_RE` bug was fixed.
18. `analyze_table_row()`'s new content checks were correctly unconditional
    (see #17), but the *wording* checks (`Multiple Actions per Step`,
    `Ambiguous Step (Table Row)`) were also made unconditional at first --
    wrong, because those judge whether a *sentence* is confusing, and a
    parameter-value table row (e.g. a comment-field test value like "maybe
    next week") isn't a sentence, it's data. Restored the parameter-table
    skip for just those two wording checks; the three content checks
    (`Hard-Coded Data (Table)`, `Magic Value (Email)`, `External Resource
    Dependency`) still run on every table regardless.
19. `LITERAL_CONTEXT_RE` (the column-header context-word check) required
    "file" as a standalone word, so a column literally named `filename`
    (one compound word, as seen in `smell-free.spec`) didn't match --
    even though `user(name)?` already got special-cased for exactly this
    reason. Extended to `file(?:name|path)?` / `path(?:name)?`, the same
    pattern already used for username. Verified this doesn't introduce
    false positives on words that merely *contain* "file"/"path" as a
    substring (`profile`, `user_profile`, `compile_path` all still
    correctly don't match, since `\b` still requires a real word start).
20. **Found by user testing, real false positive**: `Inconsistent Data
    Type`'s single-row-table check had a "sibling" heuristic -- if every
    *other* column in the row was numeric, flag this column too, even if
    its own name gave no numeric hint. Editing `qa_clean.spec`'s
    `username` value from `alice` to `23456` made the **unrelated**
    `password` column (value `secret123`) get flagged as "expected a
    numeric value" -- purely because it happened to share a row with a
    now-numeric username. Unrelated columns (name + password, product +
    price) have no reason to share a data type just because they're in
    the same row. Removed the sibling heuristic entirely; kept only the
    column's-own-name hint (`a`/`b`/`c`/`amount`/`price`/...), which is
    what actually justifies expecting a number. Verified: the false
    positive is gone, and the original motivating case (`a=100, b=two,
    c=300` in `qa_table_invalid.spec`, where column `b`'s own name hints
    numeric) still fires correctly -- zero regression, confirmed by an
    unchanged 380-smell project total after the fix.
21. **Follow-up feature request, not a bug**: after #20 removed the flawed
    "sibling" guess, the user pointed out a real, legitimate case that was
    now missing entirely -- a `name`/`username` column holding a bare
    number (`234456`) genuinely is a type mismatch (names are written in
    letters; that's different from an `id` column, which is legitimately
    numeric). Added `ALPHA_NAME_HINT_RE`: a column whose own name matches
    `name`/`username`/`first_name`/`last_name`/`full_name`/`nickname`/
    `surname`/`customer_name`/`display_name` (explicit list, so `id`,
    `filename`, `rename`, `codename` don't false-match) now flags
    `Inconsistent Data Type` if its value is purely numeric -- regardless
    of row count or any other column, judged only by that column's own
    meaning (the same principle #20 established, applied to the
    complementary case). Verified against the user's exact scenario
    (`username=234456`) and against the full project: only `qa_clean.spec`
    changed (+1), everything else identical.

---

## 5. Things flagged but intentionally NOT changed

- `auth.py`: plaintext password storage, hardcoded JWT secret key. Real
  findings, but changing auth mechanics is an architecture decision with its
  own risk (breaking existing `users.json`), out of scope for a
  smell-detection accuracy pass — ask explicitly if you want this hardened.
- `External Resource Dependency` / `Hard-Coded URL` overlap on table cells —
  cosmetically redundant but not incorrect; left as-is rather than making a
  judgment call about which detector should "win."

---

## 6. Where things live (for future changes)

- All detection logic: `smell_analysis.py` (single file, ~1600 lines).
  Search for `add_row(` / `add_smell(` to find every trigger site; the smell
  type name is always the argument right after the line number / step text.
- Dashboard JSON schema conversion: `results_to_dashboard()` in
  `smell_analysis.py` — this is what `app.py` actually reads.
- Dashboard backend: `app.py`. Dashboard frontend: `dashboard/static/app.js`
  + `dashboard/templates/*.html`.
- Exports: `export_reports.py` (`build_csv`/`build_excel`/`build_pdf`).
- To add a brand-new smell type: write the detector function near the
  existing ones in `smell_analysis.py`, call `add_row()`/`add_smell()` with a
  new type-name string, then **add that name to `app.js`'s `colors` map**
  (Section 4, bug #13, is exactly the bug you'll reintroduce if you forget
  this step) and to this doc's Section 2.

---

## 7. `sample_spec_data.csv` — precision/recall against known ground truth

> **Update (2026-11-15, Experiment 2 fixes).** Row "Should not fail when the
> email is invalid" is now reported only as Incorrect Assertions (it was also
> counted as an Unnecessary Negation). "Click the register button" is now also
> reported as a Non-descriptive Step Name - a known false alarm of the new
> generic-object check ("button" with a modifier is specific); it is left in
> place because the rules are frozen at the version the held-out round
> measured. All 25 planted smells are still caught.
>
> **Update (2026-11, precision fixes).** The rule changes described in
> `PROGRESS.md` ("Precision fixes") resolved three of the four debatable
> detections below: `Enter the quantity <quantity> for item <sku>` is no longer
> a Missing Assertion (Missing Assertions now looks at later steps), `Assert the
> response status code is 200` is no longer a magic number (HTTP status codes
> are allowed), and `Click the register button` is no longer an Insufficient
> Wait (only fixed or vague delays are). The `Should not fail` /
> `Conditional Steps` collision had already been fixed when "should" was
> removed from the conditional words. The text below records the original
> measurement.

27 data rows (`scenario,tags,step` columns), 5 scenarios, with **25 smell
instances deliberately planted** across 23 rows, plus 3 "control" rows meant
to probe for false positives. Uploaded via `/api/upload-spec` (the real
upload endpoint, not a shortcut) → **45 total smells detected**.

**Recall: 25/25 planted smells caught (100%).** Nothing planted was missed.

**Precision: every one of the 45 detections was manually traced against the
actual step text and confirmed to correctly match the tool's own defined
rule** (0 unexplainable detections, 0 crashes, 0 bugs) — i.e. **100% rule-
consistency**. The 20 "extra" detections beyond the 25 planted ones are
real secondary smells in the same text that weren't part of the original
plan (e.g. `"Click the register button"` was planted for `UI Element
Dependency`, but — correctly — also matches `Insufficient Waits` and `Steps
with Missing Assertions`, since it's a UI action with no wait or assertion).

**Being stricter (human-judgment) precision: ~91% (41/45).** Four detections
are mechanically correct but stylistically debatable:
- `Should not fail when the email is invalid` → flagged `Conditional Steps`
  (triggers on "should") in addition to `Ambiguous Step` (also "should") —
  same underlying word driving two different smell types, arguably redundant
  rather than wrong.
- `This approach is deprecated and no longer maintained` → flagged
  `Multiple Actions per Step`. spaCy parses "is deprecated and ... maintained"
  as two conjoined verbs, but this is a single descriptive/passive sentence,
  not a "do X then do Y" action step — a real, minor precision gap in
  grammar-based multi-action detection on non-imperative phrasing.
- `Enter the quantity <quantity> for item <sku>` → flagged `Steps with
  Missing Assertions`. Correct per the rule (action verb, no assertion
  word), but this is normal, idiomatic BDD data-entry phrasing where the
  assertion is expected to come in a *later* step, not this one.
- `Assert the response status code is 200` → flagged `Hard-Coded Data
  (Numeric)` for `200`. Mechanically correct (any number >10 with no
  surrounding context requirement), but a well-known HTTP status code is a
  reasonable thing to leave literal.

None of these are bugs — they're the tool being a strict, mechanical,
per-rule detector rather than one that understands BDD authoring
conventions or sentence mood. Worth knowing when interpreting results:
expect a small amount of this kind of "technically-a-match" noise,
concentrated in `Steps with Missing Assertions`, `Multiple Actions per
Step`, and rule-collisions between semantically-overlapping word lists
(`should`/`could`/`might` appearing in both the ambiguous-words and
conditional-words lists).
