# Smell codes

| Code | Smell | What it means |
|---|---|---|
| S01 | Hard-Coded Data | A quoted literal (credential, id, path…) is written into the step instead of a <parameter>. |
| S02 | Hard-Coded Data (Numeric) | A magic number is written into the step; name it with a <parameter> or explain it. |
| S03 | Hard-Coded Named Entity | A specific person, organization or place name (found by NER) is baked into the step. |
| S04 | Steps with SQL Queries | Raw SQL inside a step couples the specification to the database schema. |
| S05 | Ambiguous Step | Vague words (some, maybe, etc., typically…) make the expected behaviour unclear. |
| S06 | Steps with Ambiguous Keywords | Imprecise quantities (several, many, appropriate…) where a concrete value is needed. |
| S07 | Conditional Steps | If/unless/otherwise logic inside a step hides two behaviours in one; split it. (“Check if …” is a check, not a branch.) |
| S08 | Multiple Actions per Step | The step chains several actions (…and then…). One step should do one thing. |
| S09 | Hard-to-Understand Steps | A long step packed with clauses and conjunctions. |
| S10 | Unnecessary Negations | Double negation, or a negated assertion, where a positive statement reads better. |
| S11 | Misleading Step Definitions | A very short negated step whose intent is easy to misread. |
| S12 | Non-descriptive Step Names | A generic verb (do, run, process…) with too little detail to know what happens. |
| S13 | Steps with Mixed Languages | Letters from another language or script (é, ü, ç…) mixed into an English step. |
| S14 | Steps with Formatting Issues | Inconsistent spacing inside the step text. |
| S15 | Verbose Step Definitions | Explanatory filler (in order to, so that, because…) in a long step. |
| S16 | Long Step Name | The step text is very long; split it or move detail into a table. |
| S17 | Unclear Setup Steps | A Given / precondition step that is too vague or terse to set up a concrete state. |
| S18 | Untestable Steps | Frequency words (sometimes, usually…) describe behaviour no test can verify. |
| S19 | Deprecated Steps | The step mentions deprecated, legacy or obsolete behaviour. |
| S20 | Unclear Assertions | Says verify/check but not what the expected value is. |
| S21 | Incorrect Assertions | Asserts the absence of failure (“should not fail”) instead of a real outcome. |
| S22 | Steps with UI Assertions | Asserts a visual property (colour, font, pixels…) rather than behaviour. |
| S23 | UI Element Dependency | The step names UI widgets (button, link, dropdown…) instead of user intent. |
| S24 | Insufficient Waits | A fixed or vague delay (“wait 5 seconds”, “wait a while”) instead of waiting for a condition — slow and flaky. |
| S25 | Unmaintainable Steps | Locators (xpath, css=, By., indexes) are baked into the specification text. |
| S26 | Steps with External Data Sources | Depends on a database, API, CSV or service the test does not control. |
| S27 | Steps with External Dependencies | Depends on a third-party, remote or upstream system. |
| S28 | Steps with Side Effects | Mutates shared state (deletes records, sends email, charges payment…). |
| S29 | Complicated Step Definitions | A long step describing computation (calculate, transform, parse…). |
| S30 | Steps with Overly Complex Logic | The step describes complex or “advanced” logic in a long sentence. |
| S31 | Steps with Complex Loops | Looping words (for each, while, until, repeat…) put control flow in the spec. |
| S32 | Excessive Parameters | More than five <parameters> in one step makes it hard to read. |
| S33 | Invalid Placeholder | Nested or malformed angle brackets (<< >>) in a placeholder. |
| S34 | Invalid Gauge Syntax | A heading, step marker or <parameter> that Gauge cannot parse. |
