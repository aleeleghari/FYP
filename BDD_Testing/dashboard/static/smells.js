// ============================================================================
// Smell catalog + glossary — the "what does this mean?" layer of the UI.
// One short, plain-language line per smell type the detector can emit
// (smell_analysis.py / mapping_smells.py). Severity comes from the data
// (severity.py); this file only explains.
// ============================================================================
window.SMELL_CATEGORIES = {
  data:        { label: 'Hard-coded data',        hint: 'Literal values that belong in parameters, fixtures or config.' },
  clarity:     { label: 'Clarity & wording',      hint: 'Steps that are vague, overloaded or hard to read.' },
  assertions:  { label: 'Assertions',             hint: 'Missing, vague or overloaded verification.' },
  brittleness: { label: 'Brittleness',            hint: 'Steps tied to UI details, timing or outside systems.' },
  duplication: { label: 'Duplication',            hint: 'Repeated steps, scenarios, tags or setup.' },
  tables:      { label: 'Tables & parameters',    hint: 'Broken or inconsistent data tables and <params>.' },
  size:        { label: 'Size & complexity',      hint: 'Scenarios, specs or steps that do too much.' },
  structure:   { label: 'Structure & syntax',     hint: 'Empty, malformed or unparsable spec content.' },
  mapping:     { label: 'Spec ↔ code mapping',    hint: 'Found by the NLP mapping, comparing specs with step code.' },
};

window.SMELL_CATALOG = {
  // ---- hard-coded data ----
  // Values passed the Gauge way -- a "quoted argument", a <parameter> or a data
  // table cell -- are Gauge syntax, not hard-coded data, and are never reported.
  'Hard-Coded Data':                 ['data', 'A value (a password after “password”, a date, an ID such as INV-2024) is typed into the step wording itself instead of being passed as a "quoted argument" or <parameter>.'],
  'Hard-Coded Data (Numeric)':       ['data', 'A magic number is typed into the step wording; pass it as an argument or <parameter>.'],
  'Magic Value (Email)':             ['data', 'An email address is typed into the step wording instead of being passed as an argument.'],
  'External Resource Dependency':    ['data', 'The step wording points at an external URL or file path the test silently depends on.'],
  'Hard-Coded Named Entity':         ['data', 'A person, organization or place name (found by NER) is typed into the step wording instead of being passed as an argument.'],
  'Steps with SQL Queries':          ['data', 'Raw SQL inside a step couples the specification to the database schema.'],

  // ---- clarity & wording ----
  'Ambiguous Step':                  ['clarity', 'Vague words (some, maybe, etc., typically…) make the expected behaviour unclear.'],
  'Ambiguous Step (Table Row)':      ['clarity', 'A table cell holds only a vague word (maybe, etc.) where a test value should be.'],
  'Steps with Ambiguous Keywords':   ['clarity', 'Imprecise quantities (several, many, appropriate…) where a concrete value is needed.'],
  'Conditional Steps':               ['clarity', 'If/unless/otherwise logic inside a step hides two behaviours in one; split it. (“Check if …” is a check, not a branch.)'],
  'Multiple Actions per Step':       ['clarity', 'The step chains several actions (…and then…). One step should do one thing.'],
  'Hard-to-Understand Steps':        ['clarity', 'A long step packed with clauses and conjunctions.'],
  'Unnecessary Negations':           ['clarity', 'Double negation, or a negated assertion, where a positive statement reads better.'],
  'Misleading Step Definitions':     ['clarity', 'A very short negated step whose intent is easy to misread.'],
  'Non-descriptive Step Names':      ['clarity', 'A generic verb (do, run, process…) with too little detail to know what happens.'],
  'Steps with Mixed Languages':      ['clarity', 'Letters from another language or script (é, ü, ç…) mixed into an English step.'],
  'Steps with Formatting Issues':    ['clarity', 'Inconsistent spacing inside the step text.'],
  'Verbose Step Definitions':        ['clarity', 'Explanatory filler (in order to, so that, because…) in a long step.'],
  'Long Step Name':                  ['clarity', 'The step text is very long; split it or move detail into a table.'],
  'Unclear Setup Steps':             ['clarity', 'A Given / precondition step that is too vague or terse to set up a concrete state.'],
  'Untestable Steps':                ['clarity', 'Frequency words (sometimes, usually…) describe behaviour no test can verify.'],
  'Deprecated Steps':                ['clarity', 'The step mentions deprecated, legacy or obsolete behaviour.'],

  // ---- assertions ----
  'Unclear Assertions':              ['assertions', 'Says verify/check but not what the expected value is.'],
  'Steps with Missing Assertions':   ['assertions', 'An action whose result no later step in the scenario checks.'],
  'Missing Assertion (Scenario)':    ['assertions', 'A whole scenario performs steps but never checks an outcome.'],
  'Assertion Roulette':              ['assertions', 'Many assertions in one scenario — when it fails, it is hard to tell which one.'],
  'Incorrect Assertions':            ['assertions', 'Asserts the absence of failure (“should not fail”) instead of a real outcome.'],
  'Steps with UI Assertions':        ['assertions', 'Asserts a visual property (colour, font, pixels…) rather than behaviour.'],

  // ---- brittleness ----
  'UI Element Dependency':           ['brittleness', 'The step names UI widgets (button, link, dropdown…) instead of user intent.'],
  'Insufficient Waits':              ['brittleness', 'A fixed or vague delay (“wait 5 seconds”, “wait a while”) instead of waiting for a condition — slow and flaky.'],
  'Unmaintainable Steps':            ['brittleness', 'Locators (xpath, css=, By., indexes) are baked into the specification text.'],
  'Steps with External Data Sources':['brittleness', 'Reads from a database, API or data file the test does not control.'],
  'Steps with External Dependencies':['brittleness', 'Depends on a third-party, remote or upstream system.'],
  'Steps with Side Effects':         ['brittleness', 'Mutates shared state (deletes records, sends email, charges payment…).'],

  // ---- duplication ----
  'Duplicate Step (Within Scenario)':['duplication', 'The same step appears twice in one scenario.'],
  'Duplicate Step (Cross-File)':     ['duplication', 'A step reworded slightly in another spec, or a block of 3+ steps copied between specs; use one wording or a Gauge concept.'],
  'Duplicate Tags':                  ['duplication', 'The same tag is listed more than once.'],
  'Redundant Preconditions':         ['duplication', 'The same set-up steps are repeated in every scenario (or several Given steps in one); context steps would hold them once.'],
  'Repetitive Steps':                ['duplication', 'Three or more steps in a row differ only in their values; one step with a data table would do.'],

  // ---- tables & parameters ----
  'Malformed Table':                 ['tables', 'A data table is missing its header, separator row or leading “|”.'],
  'Inconsistent Columns':            ['tables', 'A table row has a different number of columns from the header.'],
  'Inconsistent Data Type':          ['tables', 'A column mixes numbers and text, or a name column holds a number.'],
  'Empty Table Cell':                ['tables', 'A table cell (or a whole row) is empty.'],
  'Empty Data Table':                ['tables', 'A table has a header but no data rows.'],
  'Large Data Table':                ['tables', 'A table with very many rows; consider an external data file.'],
  'Missing Parameter':               ['tables', 'A <parameter> is empty, or has no matching column in its data table.'],
  'Invalid Placeholder':             ['tables', 'Nested or malformed angle brackets (<< >>) in a placeholder.'],
  'Excessive Parameters':            ['tables', 'More than five <parameters> in one step makes it hard to read.'],

  // ---- size & complexity ----
  'Long Scenario':                   ['size', 'The scenario has a very high word count across its steps.'],
  'Long Scenario (Step Count)':      ['size', 'The scenario has too many steps; split it into focused scenarios.'],
  'Overly Large Specification':      ['size', 'One spec file holds very many steps; split it by feature area.'],
  'Complicated Step Definitions':    ['size', 'A long step describing computation (calculate, transform, parse…).'],
  'Steps with Overly Complex Logic': ['size', 'The step describes complex or “advanced” logic in a long sentence.'],
  'Steps with Complex Loops':        ['size', 'Looping words (for each, while, until, repeat…) put control flow in the spec.'],

  // ---- structure & syntax ----
  'Empty Scenario':                  ['structure', 'A scenario heading with no steps under it.'],
  'Empty Step Definitions':          ['structure', 'A step marker (*) with no text after it.'],
  'Empty Tags':                      ['structure', 'The tags line contains an empty entry (e.g. a trailing comma).'],
  'Invalid Gauge Syntax':            ['structure', 'A heading, step marker or <parameter> that Gauge cannot parse.'],
  'File Parse Error':                ['structure', 'The file could not be read or parsed at all.'],
  'CSV Parse Error':                 ['structure', 'The uploaded CSV could not be parsed.'],
  'CSV Row Parse Error':             ['structure', 'One CSV row could not be parsed.'],

  // ---- mapping (Phase 2) ----
  'Orphaned Step':                   ['mapping', 'No implementation is similar enough to this step — it may have no code behind it.'],
  'Weak Step Mapping':               ['mapping', 'The step maps to code, but its wording has drifted from the implementation.'],
  'Unmapped Step Implementation':    ['mapping', 'Step code (or a concept) that no specification uses — possibly dead code.'],
};

window.smellInfo = function (type) {
  const entry = window.SMELL_CATALOG[type];
  const cat = entry ? entry[0] : 'structure';
  return {
    category: cat,
    categoryLabel: (window.SMELL_CATEGORIES[cat] || {}).label || 'Other',
    description: entry ? entry[1] : 'Detected by the rule-based smell analyzer.',
  };
};

// Terms used across the dashboard, shown in the Help panel and as tooltips.
window.GLOSSARY = [
  ['Test smell', 'A pattern in a specification that is not a bug, but makes tests harder to read, trust or maintain.'],
  ['Finding', 'One detected smell at one place in a spec (file + line). A spec can have many findings.'],
  ['No findings', 'The analyzer detected zero smells in that spec. It does not mean the spec was run or passed — Gauge specs are not executed.'],
  ['Severity', 'High: correctness or risk problems. Medium: readability and maintenance. Low: style and housekeeping.'],
  ['Mapping', 'Matching each specification step to the code (@step function or Gauge concept) that implements it, by NLP text similarity.'],
  ['Mapped', 'The best implementation scored at or above the method’s threshold (0.50 for Fast and Semantic, 0.40 for Deep).'],
  ['Weak mapping', 'Mapped, but less than 0.15 above the threshold — the step wording has drifted from its implementation.'],
  ['Orphaned', 'No implementation scored above the threshold: the step may have no code behind it.'],
  ['Similarity', 'How alike the step and its matched implementation are, from 0 (unrelated) to 1 (identical wording).'],
  ['Confidence', 'How clearly the best match beats the runner-up. Low confidence means two implementations fit almost equally well.'],
  ['Coverage', 'The share of specification steps that received a mapping.'],
  ['Segment', 'What a step does: User Action (a person acts), System Action (the system acts or is set up), System Response (an outcome is checked), or Not Identified.'],
  ['Concept', 'A Gauge .cpt file: a reusable higher-level step made of other steps. Specs can call concepts like any step.'],
  ['Fast, Semantic and Deep mapping', 'Fast compares word overlap (TF-IDF) in seconds. Semantic also compares word meanings (300-d embeddings). Deep compares whole-sentence meaning with Sentence-BERT — the most accurate on reworded steps; shown only when installed.'],
];
