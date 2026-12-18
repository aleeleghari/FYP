# Paraphrase-robustness experiment — results

Generated 2026-11-13 05:07 · 26 implementations · 124 cases (identity 26, light 26, moderate 26, heavy 26, negative 20) · bootstrap 95% CI, seed 20261113.

> **Paraphrases are AI-drafted and NOT yet human-reviewed.** Review them (experiments/paraphrase/paraphrases.json) before citing these numbers.

## Top-1 accuracy by how differently the step is worded

| Method | identity | light | moderate | heavy | all paraphrased (95% CI) | MRR |
|---|---|---|---|---|---|---|
| Exact step match (Gauge identity) | 100.0% | 3.8% | 0.0% | 0.0% | **1.3%** (0.0%–3.8%) | 0.052 |
| Edit distance | 100.0% | 100.0% | 76.9% | 23.1% | **66.7%** (56.4%–76.9%) | 0.725 |
| TF-IDF (tool: Fast mode) | 100.0% | 88.5% | 73.1% | 7.7% | **56.4%** (46.2%–67.9%) | 0.621 |
| Word embeddings only | 100.0% | 80.8% | 73.1% | 26.9% | **60.3%** (50.0%–70.5%) | 0.671 |
| Combined (tool: Semantic mode) | 100.0% | 80.8% | 69.2% | 26.9% | **59.0%** (48.7%–69.2%) | 0.678 |
| Sentence-BERT (MiniLM) | 100.0% | 100.0% | 100.0% | 65.4% | **88.5%** (80.8%–94.9%) | 0.928 |

## Telling mapped steps from orphans (paraphrased + negative cases)

| Method | Orphan-separation AUC | Accuracy @ tool threshold 0.50 | Accuracy, threshold cross-validated† | Best threshold | Accuracy @ best threshold* |
|---|---|---|---|---|---|
| Exact step match (Gauge identity) | 0.506 | — | **20.4%** | 1.00 | 21.4% |
| Edit distance | 0.750 | — | **63.3%** | 0.50 | 65.3% |
| TF-IDF (tool: Fast mode) | 0.831 | 33.7% | **59.2%** | 0.09 | 62.2% |
| Word embeddings only | 0.798 | — | **55.1%** | 0.77 | 58.2% |
| Combined (tool: Semantic mode) | 0.874 | 59.2% | **60.2%** | 0.49 | 60.2% |
| Sentence-BERT (MiniLM) | 0.921 | — | **79.6%** | 0.41 | 82.7% |

† the threshold is chosen on half of the implementations and accuracy is measured on the other half (2-fold, folds split by implementation) — the fair cross-method comparison.
\* tuned on this same data, so optimistic; shown for reference only.

## How to read this

- **identity** rows are a sanity check — every reasonable method gets the implementation's own wording right.
- **Exact match** shows what plain string matching can do: it can only find a step written word-for-word.
- The gap between exact match and the NLP methods on **light → heavy** rewording is the evidence that NLP is needed.
- **AUC** near 1.0 means the method's confidence cleanly separates real matches from steps with no code; 0.5 is guessing.
