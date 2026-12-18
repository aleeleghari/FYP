# Annotation study — results

Generated 2026-11-15 03:56 · status: **FINAL**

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

Micro precision **0.891**, recall **0.815**, F1 **0.851** · macro F1 0.515

| Smell type | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| Hard-Coded Data | 0.967 | 0.843 | 0.901 | 59 | 2 | 11 |
| UI Element Dependency | 0.975 | 0.951 | 0.963 | 39 | 1 | 2 |
| Multiple Actions per Step | 0.957 | 0.917 | 0.936 | 22 | 1 | 2 |
| Hard-Coded Named Entity | 1.000 | 0.929 | 0.963 | 13 | 0 | 1 |
| Hard-Coded Data (Numeric) | 0.875 | 0.583 | 0.700 | 7 | 1 | 5 |
| Non-descriptive Step Names | 0.833 | 0.833 | 0.833 | 10 | 2 | 2 |
| Long Step Name | 1.000 | 0.727 | 0.842 | 8 | 0 | 3 |
| Hard-to-Understand Steps | 0.750 | 0.600 | 0.667 | 6 | 2 | 4 |
| Unclear Assertions | 0.545 | 0.857 | 0.667 | 6 | 5 | 1 |
| Steps with External Dependencies | 1.000 | 0.250 | 0.400 | 1 | 0 | 3 |
| Conditional Steps | 1.000 | 0.667 | 0.800 | 2 | 0 | 1 |
| Unmaintainable Steps | 0.500 | 1.000 | 0.667 | 3 | 3 | 0 |
| Ambiguous Step | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 |
| Untestable Steps | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 |
| Steps with Ambiguous Keywords | 0.000 | 0.000 | 0.000 | 0 | 2 | 1 |
| Steps with Formatting Issues | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Unclear Setup Steps | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Steps with External Data Sources | 0.000 | 0.000 | 0.000 | 0 | 1 | 1 |
| Steps with Side Effects | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Steps with Complex Loops | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Steps with Mixed Languages | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with UI Assertions | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |

## Tool vs ground truth — real projects only (fixture corpus excluded) (278 steps)

Micro precision **0.874**, recall **0.881**, F1 **0.878** · macro F1 0.475

| Smell type | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| Hard-Coded Data | 0.956 | 0.878 | 0.915 | 43 | 2 | 6 |
| UI Element Dependency | 0.973 | 0.947 | 0.960 | 36 | 1 | 2 |
| Hard-Coded Named Entity | 1.000 | 1.000 | 1.000 | 10 | 0 | 0 |
| Multiple Actions per Step | 1.000 | 1.000 | 1.000 | 6 | 0 | 0 |
| Non-descriptive Step Names | 0.750 | 0.600 | 0.667 | 3 | 1 | 2 |
| Unclear Assertions | 0.333 | 0.667 | 0.444 | 2 | 4 | 1 |
| Unmaintainable Steps | 0.500 | 1.000 | 0.667 | 3 | 3 | 0 |
| Hard-Coded Data (Numeric) | 0.000 | 0.000 | 0.000 | 0 | 1 | 1 |
| Steps with Formatting Issues | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Long Step Name | 1.000 | 1.000 | 1.000 | 1 | 0 | 0 |
| Steps with External Dependencies | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Steps with Mixed Languages | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with UI Assertions | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with External Data Sources | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |

## Mapping accuracy vs annotators' chosen implementation

| Mode | accuracy | steps |
|---|---|---|
| tfidf | 75.0% | 140 |
| combined | 67.9% | 140 |
| sbert | 73.6% | 140 |
