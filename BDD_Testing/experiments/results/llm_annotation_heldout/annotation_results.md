# Annotation study — results

Generated 2026-11-15 04:01 · status: **FINAL**

- Steps in study: 400 · labelled by both annotators: 400 · still unlabelled: 0
- Disagreements: 230 · unresolved: 0

## Agreement between annotators (Cohen's kappa)

- Overall (every step × smell type): **0.555** (moderate)
- Steps where both chose exactly the same smells: 43.8%
- Correct implementation: 0.909 over 85 steps

| Smell type | kappa | agreement | A marked | B marked |
|---|---|---|---|---|
| Steps with Ambiguous Keywords | 1.000 | almost perfect | 2 | 2 |
| Unclear Setup Steps | 1.000 | almost perfect | 1 | 1 |
| Untestable Steps | 1.000 | almost perfect | 2 | 2 |
| Unmaintainable Steps | 1.000 | almost perfect | 11 | 11 |
| Steps with External Dependencies | 1.000 | almost perfect | 2 | 2 |
| Unclear Assertions | 0.923 | almost perfect | 44 | 44 |
| UI Element Dependency | 0.923 | almost perfect | 34 | 37 |
| Steps with Overly Complex Logic | 0.799 | substantial | 2 | 3 |
| Ambiguous Step | 0.745 | substantial | 6 | 10 |
| Non-descriptive Step Names | 0.679 | substantial | 18 | 11 |
| Multiple Actions per Step | 0.670 | substantial | 13 | 25 |
| Conditional Steps | 0.664 | substantial | 4 | 2 |
| Long Step Name | 0.540 | moderate | 8 | 3 |
| Hard-Coded Named Entity | 0.498 | moderate | 1 | 3 |
| Hard-Coded Data (Numeric) | 0.337 | fair | 6 | 28 |
| Hard-to-Understand Steps | 0.296 | fair | 8 | 42 |
| Hard-Coded Data | 0.187 | slight | 48 | 228 |
| Unnecessary Negations | 0.000 | slight | 0 | 5 |
| Steps with Mixed Languages | 0.000 | slight | 0 | 1 |
| Invalid Gauge Syntax | 0.000 | slight | 2 | 0 |
| Steps with Side Effects | -0.004 | poor | 4 | 1 |

## Tool vs ground truth — all projects (400 steps)

Micro precision **0.755**, recall **0.659**, F1 **0.704** · macro F1 0.460

| Smell type | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| Hard-Coded Data | 1.000 | 0.896 | 0.945 | 43 | 0 | 5 |
| Unclear Assertions | 0.900 | 0.204 | 0.333 | 9 | 1 | 35 |
| UI Element Dependency | 0.582 | 0.914 | 0.711 | 32 | 23 | 3 |
| Multiple Actions per Step | 0.857 | 0.857 | 0.857 | 12 | 2 | 2 |
| Non-descriptive Step Names | 0.600 | 0.231 | 0.333 | 3 | 2 | 10 |
| Unmaintainable Steps | 0.647 | 1.000 | 0.786 | 11 | 6 | 0 |
| Hard-Coded Data (Numeric) | 0.750 | 0.375 | 0.500 | 3 | 1 | 5 |
| Hard-to-Understand Steps | 1.000 | 0.875 | 0.933 | 7 | 0 | 1 |
| Long Step Name | 0.857 | 0.857 | 0.857 | 6 | 1 | 1 |
| Ambiguous Step | 1.000 | 1.000 | 1.000 | 6 | 0 | 0 |
| Conditional Steps | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| Steps with Side Effects | 0.000 | 0.000 | 0.000 | 0 | 0 | 3 |
| Steps with Ambiguous Keywords | 0.000 | 0.000 | 0.000 | 0 | 0 | 2 |
| Untestable Steps | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 |
| Steps with External Dependencies | 0.000 | 0.000 | 0.000 | 0 | 0 | 2 |
| Steps with Overly Complex Logic | 0.000 | 0.000 | 0.000 | 0 | 0 | 2 |
| Hard-Coded Named Entity | 0.250 | 1.000 | 0.400 | 1 | 3 | 0 |
| Unclear Setup Steps | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Steps with Mixed Languages | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with External Data Sources | 0.000 | 0.000 | 0.000 | 0 | 4 | 0 |
| Steps with Complex Loops | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |

## Tool vs ground truth — real projects only (fixture corpus excluded) (315 steps)

Micro precision **0.702**, recall **0.696**, F1 **0.699** · macro F1 0.342

| Smell type | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| Hard-Coded Data | 1.000 | 1.000 | 1.000 | 39 | 0 | 0 |
| Unclear Assertions | 0.833 | 0.151 | 0.256 | 5 | 1 | 28 |
| UI Element Dependency | 0.600 | 0.909 | 0.723 | 30 | 20 | 3 |
| Unmaintainable Steps | 0.647 | 1.000 | 0.786 | 11 | 6 | 0 |
| Non-descriptive Step Names | 0.000 | 0.000 | 0.000 | 0 | 1 | 5 |
| Hard-Coded Data (Numeric) | 0.000 | 0.000 | 0.000 | 0 | 1 | 2 |
| Multiple Actions per Step | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 |
| Hard-Coded Named Entity | 0.000 | 0.000 | 0.000 | 0 | 2 | 0 |
| Steps with Mixed Languages | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with External Data Sources | 0.000 | 0.000 | 0.000 | 0 | 4 | 0 |
| Steps with Complex Loops | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |

## Tool vs ground truth — steps whose wording was never seen while fixing rules (223 steps)

Micro precision **0.724**, recall **0.713**, F1 **0.719** · macro F1 0.449

| Smell type | precision | recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| Hard-Coded Data | 1.000 | 0.870 | 0.930 | 20 | 0 | 3 |
| UI Element Dependency | 0.526 | 0.952 | 0.678 | 20 | 18 | 1 |
| Multiple Actions per Step | 0.846 | 0.846 | 0.846 | 11 | 2 | 2 |
| Unclear Assertions | 0.857 | 0.462 | 0.600 | 6 | 1 | 7 |
| Non-descriptive Step Names | 0.667 | 0.182 | 0.286 | 2 | 1 | 9 |
| Unmaintainable Steps | 0.667 | 1.000 | 0.800 | 10 | 5 | 0 |
| Hard-Coded Data (Numeric) | 0.750 | 0.375 | 0.500 | 3 | 1 | 5 |
| Hard-to-Understand Steps | 1.000 | 0.875 | 0.933 | 7 | 0 | 1 |
| Long Step Name | 0.857 | 0.857 | 0.857 | 6 | 1 | 1 |
| Ambiguous Step | 1.000 | 1.000 | 1.000 | 6 | 0 | 0 |
| Conditional Steps | 1.000 | 1.000 | 1.000 | 4 | 0 | 0 |
| Steps with Side Effects | 0.000 | 0.000 | 0.000 | 0 | 0 | 3 |
| Steps with Ambiguous Keywords | 0.000 | 0.000 | 0.000 | 0 | 0 | 2 |
| Untestable Steps | 1.000 | 1.000 | 1.000 | 2 | 0 | 0 |
| Steps with External Dependencies | 0.000 | 0.000 | 0.000 | 0 | 0 | 2 |
| Steps with Overly Complex Logic | 0.000 | 0.000 | 0.000 | 0 | 0 | 2 |
| Unclear Setup Steps | 0.000 | 0.000 | 0.000 | 0 | 0 | 1 |
| Hard-Coded Named Entity | 0.000 | 0.000 | 0.000 | 0 | 2 | 0 |
| Steps with Mixed Languages | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |
| Steps with External Data Sources | 0.000 | 0.000 | 0.000 | 0 | 4 | 0 |
| Steps with Complex Loops | 0.000 | 0.000 | 0.000 | 0 | 1 | 0 |

## Mapping accuracy vs annotators' chosen implementation

| Mode | accuracy | steps |
|---|---|---|
| tfidf | 77.6% | 85 |
| combined | 67.1% | 85 |
| sbert | 72.9% | 85 |
