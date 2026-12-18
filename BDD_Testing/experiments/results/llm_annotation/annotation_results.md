# Annotation study — results

Generated 2026-11-15 03:22 · status: **FINAL**

- Steps in study: 400 · labelled by both annotators: 400 · still unlabelled: 0
- Disagreements: 235 · unresolved: 0

## Agreement between annotators (Cohen's kappa)

- Overall (every step × smell type): **0.525** (moderate)
- Steps where both chose exactly the same smells: 45.8%
- Correct implementation: 0.833 over 140 steps

| Smell type | kappa | agreement | A marked | B marked |
|---|---|---|---|---|
| Unclear Setup Steps | 1.000 | almost perfect | 1 | 1 |
| Untestable Steps | 1.000 | almost perfect | 2 | 2 |
| Steps with Complex Loops | 1.000 | almost perfect | 1 | 1 |
| Hard-Coded Named Entity | 0.962 | almost perfect | 14 | 13 |
| Long Step Name | 0.897 | almost perfect | 11 | 9 |
| UI Element Dependency | 0.775 | substantial | 29 | 44 |
| Non-descriptive Step Names | 0.761 | substantial | 14 | 12 |
| Steps with External Dependencies | 0.664 | substantial | 4 | 2 |
| Ambiguous Step | 0.664 | substantial | 3 | 3 |
| Multiple Actions per Step | 0.639 | substantial | 24 | 42 |
| Unmaintainable Steps | 0.498 | moderate | 3 | 1 |
| Steps with Side Effects | 0.497 | moderate | 2 | 2 |
| Hard-Coded Data (Numeric) | 0.388 | fair | 11 | 42 |
| Hard-to-Understand Steps | 0.383 | fair | 7 | 28 |
| Conditional Steps | 0.328 | fair | 3 | 3 |
| Hard-Coded Data | 0.261 | fair | 62 | 220 |
| Unclear Assertions | 0.191 | slight | 8 | 29 |
| Steps with Ambiguous Keywords | 0.000 | slight | 0 | 1 |
| Unnecessary Negations | 0.000 | slight | 0 | 4 |
| Steps with Mixed Languages | 0.000 | slight | 0 | 1 |
| Steps with UI Assertions | 0.000 | slight | 1 | 0 |
| Steps with Overly Complex Logic | 0.000 | slight | 0 | 1 |
| Invalid Gauge Syntax | 0.000 | slight | 0 | 1 |
| Steps with Formatting Issues | -0.003 | poor | 1 | 1 |
| Steps with External Data Sources | -0.003 | poor | 1 | 1 |

## Tool vs ground truth — all projects (400 steps)

Micro precision **0.510**, recall **0.679**, F1 **0.583** · macro F1 0.330

| Smell type | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| Hard-Coded Data | 0.586 | 0.929 | 0.718 | 65 | 46 | 5 |
| UI Element Dependency | 0.958 | 0.561 | 0.708 | 23 | 1 | 18 |
| Multiple Actions per Step | 0.588 | 0.833 | 0.690 | 20 | 14 | 4 |
| Hard-Coded Named Entity | 1.000 | 0.571 | 0.727 | 8 | 0 | 6 |
| Hard-Coded Data (Numeric) | 0.875 | 0.583 | 0.700 | 7 | 1 | 5 |
| Non-descriptive Step Names | 1.000 | 0.167 | 0.286 | 2 | 0 | 10 |
| Long Step Name | 0.458 | 1.000 | 0.629 | 11 | 13 | 0 |
| Hard-to-Understand Steps | 0.750 | 0.600 | 0.667 | 6 | 2 | 4 |
| Unclear Assertions | 0.000 | 0.000 | 0.000 | 0 | 37 | 7 |
| Steps with External Dependencies | 1.000 | 0.250 | 0.400 | 1 | 0 | 3 |
| Conditional Steps | 1.000 | 0.667 | 0.800 | 2 | 0 | 1 |
| Unmaintainable Steps | 0.000 | 0.000 | 0.000 | 0 | 0 | 3 |
| Ambiguous Step | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 |
| Untestable Steps | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 |
| Steps with Ambiguous Keywords | 0.000 | 0.000 | 0.000 | 0 | 3 | 1 |
| Steps with Formatting Issues | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Unclear Setup Steps | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Steps with External Data Sources | 0.143 | 1.000 | 0.250 | 1 | 6 | 0 |
| Steps with Side Effects | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Steps with Complex Loops | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Unnecessary Negations | 0.000 | 0.000 | 0.000 | 0 | 7 | 0 |
| Misleading Step Definitions | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with Mixed Languages | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Verbose Step Definitions | 0.000 | 0.000 | 0.000 | 0 | 8 | 0 |
| Steps with UI Assertions | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Complicated Step Definitions | 0.000 | 0.000 | 0.000 | 0 | 3 | 0 |

## Tool vs ground truth — real projects only (fixture corpus excluded) (278 steps)

Micro precision **0.401**, recall **0.669**, F1 **0.502** · macro F1 0.153

| Smell type | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| Hard-Coded Data | 0.516 | 0.980 | 0.676 | 48 | 45 | 1 |
| UI Element Dependency | 0.952 | 0.526 | 0.678 | 20 | 1 | 18 |
| Hard-Coded Named Entity | 1.000 | 0.600 | 0.750 | 6 | 0 | 4 |
| Multiple Actions per Step | 0.235 | 0.667 | 0.348 | 4 | 13 | 2 |
| Non-descriptive Step Names | 0.000 | 0.000 | 0.000 | 0 | 0 | 5 |
| Unclear Assertions | 0.000 | 0.000 | 0.000 | 0 | 35 | 3 |
| Unmaintainable Steps | 0.000 | 0.000 | 0.000 | 0 | 0 | 3 |
| Hard-Coded Data (Numeric) | 0.000 | 0.000 | 0.000 | 0 | 1 | 1 |
| Steps with Formatting Issues | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Long Step Name | 0.083 | 1.000 | 0.154 | 1 | 11 | 0 |
| Steps with External Dependencies | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Steps with Ambiguous Keywords | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Unnecessary Negations | 0.000 | 0.000 | 0.000 | 0 | 6 | 0 |
| Misleading Step Definitions | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with Mixed Languages | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with UI Assertions | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with External Data Sources | 0.000 | 0.000 | 0.000 | 0 | 2 | 0 |

## Mapping accuracy vs annotators' chosen implementation

| Mode | accuracy | steps |
|---|---|---|
| tfidf | 75.0% | 140 |
| combined | 67.9% | 140 |
| sbert | 73.6% | 140 |
