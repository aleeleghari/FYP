#!/usr/bin/env python
"""
Paraphrase-robustness experiment for spec-step -> implementation mapping.

Question: when a spec step is worded DIFFERENTLY from the code that implements
it, which matching method still finds the right implementation?

Methods compared on identical input (arguments stripped with
mapping_engine.abstract_arguments, as the tool does):

  exact     Gauge's own step identity (what plain string matching achieves)
  edit      character edit similarity (difflib ratio)
  tfidf     the tool's "Fast" mode: TF-IDF over regex-tokenised text
  embedding mean of 300-d spaCy word vectors (en_core_web_md) only
  combined  the tool's "Semantic" mode: embedding + TF-IDF + POS + domain
  sbert     Sentence-BERT all-MiniLM-L6-v2 (only if sentence-transformers is
            installed: pip install -r requirements-experiments.txt)

Metrics (all threshold-free except the last two):
  top-1     the best-scoring implementation is an accepted answer
            (ties broken pessimistically: a tie with a wrong answer is wrong)
  MRR       mean reciprocal rank of the first accepted answer
  AUC       how well the best score separates steps that HAVE an
            implementation from steps that do not (orphans); 0.5 = chance
  acc@0.50  end-to-end accuracy at the tool's own threshold (tool methods only)
  acc@best  end-to-end accuracy at the best threshold for that method
            (optimistic: tuned on this data; reported for fair cross-method
            comparison because score scales differ)

95% confidence intervals: percentile bootstrap over cases (2000 resamples,
fixed seed), so results are reproducible.

Usage:
    python experiments/paraphrase/run_paraphrase.py            # all methods
    python experiments/paraphrase/run_paraphrase.py --no-sbert
Outputs: experiments/results/paraphrase_results.{json,md} and
         paraphrase_cases.csv (one row per case x method, for inspection).
"""

from __future__ import annotations

import argparse
import csv
import difflib
import json
import os
import sys
import time
from typing import Callable, Dict, List

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from gauge_parser import gauge_step_signature  # noqa: E402
from mapping_engine import abstract_arguments, DEFAULT_THRESHOLD  # noqa: E402

RESULTS = os.path.join(os.path.dirname(HERE), "results")
LEVELS = ["identity", "light", "moderate", "heavy"]
SEED = 20261113


# ------------------------------------------------------------------ data
def load_cases(path: str = os.path.join(HERE, "paraphrases.json")):
    data = json.load(open(path, encoding="utf-8"))
    targets: List[str] = data["targets"]
    cases = []
    for g in data["groups"]:
        assert g["target"] in targets, g["target"]
        for a in g["accept"]:
            assert a in targets, f"unknown accepted target {a!r}"
        cases.append({"text": g["target"], "level": "identity", "accept": g["accept"]})
        for lvl in ("light", "moderate", "heavy"):
            cases.append({"text": g[lvl], "level": lvl, "accept": g["accept"]})
    for n in data["negatives"]:
        cases.append({"text": n, "level": "negative", "accept": []})
    return data, targets, cases


# --------------------------------------------------------------- scorers
def _norm(t: str) -> str:
    return " ".join(abstract_arguments(t).lower().replace(".", " ").split())


def score_exact(queries, targets):
    sig = [gauge_step_signature(t) for t in targets]
    return np.array([[1.0 if gauge_step_signature(q) == s else 0.0 for s in sig] for q in queries])


def score_edit(queries, targets):
    tn = [_norm(t) for t in targets]
    return np.array([[difflib.SequenceMatcher(None, _norm(q), t).ratio() for t in tn] for q in queries])


def _cosine(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    an = np.linalg.norm(a, axis=1, keepdims=True); an[an == 0] = 1e-9
    bn = np.linalg.norm(b, axis=1, keepdims=True); bn[bn == 0] = 1e-9
    return (a / an) @ (b / bn).T


def _engine_scorer(representation: str, nlp_none: bool):
    def score(queries, targets):
        from feature_extractor import FeatureExtractor
        from mapping_engine import MappingEngine
        fe = FeatureExtractor(nlp=None) if nlp_none else FeatureExtractor()
        eng = MappingEngine(extractor=fe, representation=representation)
        qa = [abstract_arguments(q) for q in queries]
        ta = [abstract_arguments(t) for t in targets]
        fe.fit(qa + ta)          # transductive fit, exactly as the tool does
        qv = np.vstack([eng._vector(fe.extract(t)) for t in qa])
        tv = np.vstack([eng._vector(fe.extract(t)) for t in ta])
        return _cosine(qv, tv)
    return score


def score_sbert(queries, targets):
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    qv = model.encode([abstract_arguments(q) for q in queries], normalize_embeddings=True)
    tv = model.encode([abstract_arguments(t) for t in targets], normalize_embeddings=True)
    return np.asarray(qv) @ np.asarray(tv).T


METHODS: Dict[str, tuple] = {
    "exact": ("Exact step match (Gauge identity)", score_exact, False),
    "edit": ("Edit distance", score_edit, False),
    "tfidf": ("TF-IDF (tool: Fast mode)", _engine_scorer("tfidf", True), True),
    "embedding": ("Word embeddings only", _engine_scorer("embedding", False), False),
    "combined": ("Combined (tool: Semantic mode)", _engine_scorer("combined", False), True),
    "sbert": ("Sentence-BERT (MiniLM)", score_sbert, False),
}


# --------------------------------------------------------------- metrics
def case_outcomes(scores: np.ndarray, targets: List[str], cases) -> List[dict]:
    out = []
    for row, c in zip(scores, cases):
        best = float(row.max())
        if not c["accept"]:
            out.append({"best": best, "top1": None, "rr": None, "pred": targets[int(row.argmax())]})
            continue
        acc = np.array([t in c["accept"] for t in targets])
        best_ok = float(row[acc].max())
        # pessimistic: any wrong target scoring >= the best accepted one outranks it
        rank = 1 + int(np.sum((row >= best_ok) & ~acc))
        out.append({"best": best, "top1": rank == 1, "rr": 1.0 / rank, "pred": targets[int(row.argmax())]})
    return out


def auc(pos: List[float], neg: List[float]) -> float:
    """P(score_pos > score_neg) + 0.5 * P(tie): the Mann-Whitney AUC."""
    if not pos or not neg:
        return float("nan")
    p = np.asarray(pos)[:, None]; n = np.asarray(neg)[None, :]
    return float(((p > n).sum() + 0.5 * (p == n).sum()) / (p.size * n.size))


def end_to_end(outcomes, cases, threshold: float) -> float:
    ok = 0
    for o, c in zip(outcomes, cases):
        if c["accept"]:
            ok += int(o["best"] >= threshold and o["top1"])
        else:
            ok += int(o["best"] < threshold)
    return ok / len(cases)


def best_threshold(outcomes, cases):
    cands = sorted({round(o["best"], 6) for o in outcomes} | {0.0, 1.0001})
    best = max(cands, key=lambda t: (end_to_end(outcomes, cases, t), -abs(t - 0.5)))
    return best, end_to_end(outcomes, cases, best)


def cv_threshold_accuracy(outcomes, cases, folds: int = 2):
    """Threshold chosen on some folds, accuracy measured on the held-out fold.
    Folds split by implementation (all rewordings of one target stay together,
    so a threshold never sees the case it is tested on). Returns
    (mean held-out accuracy, list of chosen thresholds)."""
    keys = sorted({tuple(c["accept"]) for c in cases if c["accept"]})
    fold_of_key = {k: i % folds for i, k in enumerate(keys)}
    neg_i = 0
    fold_of = []
    for c in cases:
        if c["accept"]:
            fold_of.append(fold_of_key[tuple(c["accept"])])
        else:
            fold_of.append(neg_i % folds); neg_i += 1
    accs, ths = [], []
    for f in range(folds):
        tr = [(o, c) for o, c, k in zip(outcomes, cases, fold_of) if k != f]
        te = [(o, c) for o, c, k in zip(outcomes, cases, fold_of) if k == f]
        th, _ = best_threshold([o for o, _ in tr], [c for _, c in tr])
        accs.append(end_to_end([o for o, _ in te], [c for _, c in te], th) * len(te))
        ths.append(th)
    return sum(accs) / len(cases), ths


def bootstrap_ci(values: List[float], rng, n: int = 2000):
    v = np.asarray(values, dtype=float)
    if v.size == 0:
        return (float("nan"), float("nan"))
    idx = rng.integers(0, v.size, size=(n, v.size))
    means = v[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def evaluate(name: str, scores: np.ndarray, targets, cases, tool: bool) -> dict:
    rng = np.random.default_rng(SEED)
    outs = case_outcomes(scores, targets, cases)
    res = {"method": name, "by_level": {}}
    for lvl in LEVELS + ["paraphrased"]:
        sel = [o for o, c in zip(outs, cases)
               if (c["level"] == lvl or (lvl == "paraphrased" and c["level"] in ("light", "moderate", "heavy")))]
        t1 = [float(o["top1"]) for o in sel]
        lo, hi = bootstrap_ci(t1, rng)
        res["by_level"][lvl] = {"n": len(sel), "top1": float(np.mean(t1)) if t1 else float("nan"),
                                "top1_ci": [lo, hi], "mrr": float(np.mean([o["rr"] for o in sel])) if sel else float("nan")}
    pos = [o["best"] for o, c in zip(outs, cases) if c["accept"] and c["level"] != "identity"]
    neg = [o["best"] for o, c in zip(outs, cases) if not c["accept"]]
    res["orphan_auc"] = auc(pos, neg)
    para_cases = [c for c in cases if c["level"] != "identity"]
    para_outs = [o for o, c in zip(outs, cases) if c["level"] != "identity"]
    res["acc_at_default"] = end_to_end(para_outs, para_cases, DEFAULT_THRESHOLD) if tool else None
    th, acc = best_threshold(para_outs, para_cases)
    res["best_threshold"], res["acc_at_best"] = th, acc
    res["acc_cv"], res["cv_thresholds"] = cv_threshold_accuracy(para_outs, para_cases)
    res["outcomes"] = outs
    return res


# ---------------------------------------------------------------- report
def pct(x):
    return "—" if x is None or x != x else f"{100 * x:.1f}%"


def render_markdown(results: List[dict], meta: dict) -> str:
    L = ["# Paraphrase-robustness experiment — results", "",
         f"Generated {meta['generated']} · {meta['n_targets']} implementations · "
         f"{meta['n_cases']} cases ({meta['counts']}) · bootstrap 95% CI, seed {SEED}.", "",
         "> " + ("Paraphrases have been reviewed by the project team." if meta["reviewed"] else
                 "**Paraphrases are AI-drafted and NOT yet human-reviewed.** Review them "
                 "(experiments/paraphrase/paraphrases.json) before citing these numbers."), "",
         "## Top-1 accuracy by how differently the step is worded", "",
         "| Method | identity | light | moderate | heavy | all paraphrased (95% CI) | MRR |",
         "|---|---|---|---|---|---|---|"]
    for r in results:
        b = r["by_level"]; p = b["paraphrased"]
        L.append(f"| {r['label']} | {pct(b['identity']['top1'])} | {pct(b['light']['top1'])} | "
                 f"{pct(b['moderate']['top1'])} | {pct(b['heavy']['top1'])} | "
                 f"**{pct(p['top1'])}** ({pct(p['top1_ci'][0])}–{pct(p['top1_ci'][1])}) | {p['mrr']:.3f} |")
    L += ["", "## Telling mapped steps from orphans (paraphrased + negative cases)", "",
          "| Method | Orphan-separation AUC | Accuracy @ tool threshold 0.50 | Accuracy, threshold cross-validated† | Best threshold | Accuracy @ best threshold* |",
          "|---|---|---|---|---|---|"]
    for r in results:
        L.append(f"| {r['label']} | {r['orphan_auc']:.3f} | {pct(r['acc_at_default'])} | **{pct(r['acc_cv'])}** | "
                 f"{r['best_threshold']:.2f} | {pct(r['acc_at_best'])} |")
    L += ["", "† the threshold is chosen on half of the implementations and accuracy is measured on the other half "
          "(2-fold, folds split by implementation) — the fair cross-method comparison.",
          "\\* tuned on this same data, so optimistic; shown for reference only.", "",
          "## How to read this", "",
          "- **identity** rows are a sanity check — every reasonable method gets the implementation's own wording right.",
          "- **Exact match** shows what plain string matching can do: it can only find a step written word-for-word.",
          "- The gap between exact match and the NLP methods on **light → heavy** rewording is the evidence that NLP is needed.",
          "- **AUC** near 1.0 means the method's confidence cleanly separates real matches from steps with no code; 0.5 is guessing.",
          ""]
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--no-sbert", action="store_true", help="skip Sentence-BERT")
    ap.add_argument("--out", default=RESULTS)
    args = ap.parse_args(argv)

    data, targets, cases = load_cases()
    queries = [c["text"] for c in cases]
    os.makedirs(args.out, exist_ok=True)

    results = []
    for key, (label, fn, tool) in METHODS.items():
        if key == "sbert":
            if args.no_sbert:
                continue
            try:
                import sentence_transformers  # noqa: F401
            except ImportError:
                print("  [skip] sbert: sentence-transformers not installed "
                      "(pip install -r requirements-experiments.txt)")
                continue
        t0 = time.time()
        scores = fn(queries, targets)
        r = evaluate(key, scores, targets, cases, tool)
        r["label"], r["seconds"] = label, round(time.time() - t0, 2)
        results.append(r)
        p = r["by_level"]["paraphrased"]
        print(f"  {label:36s} paraphrased top-1 {pct(p['top1']):>6}  AUC {r['orphan_auc']:.3f}  ({r['seconds']}s)")

    counts = {}
    for c in cases:
        counts[c["level"]] = counts.get(c["level"], 0) + 1
    meta = {"generated": time.strftime("%Y-%m-%d %H:%M"), "n_targets": len(targets), "n_cases": len(cases),
            "counts": ", ".join(f"{k} {v}" for k, v in counts.items()), "reviewed": bool(data.get("reviewed"))}

    with open(os.path.join(args.out, "paraphrase_results.md"), "w", encoding="utf-8") as f:
        f.write(render_markdown(results, meta))
    with open(os.path.join(args.out, "paraphrase_results.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "results": [{k: v for k, v in r.items() if k != "outcomes"} for r in results]},
                  f, indent=2)
    with open(os.path.join(args.out, "paraphrase_cases.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["method", "level", "step", "accepted", "predicted", "best_score", "top1_correct"])
        for r in results:
            for o, c in zip(r["outcomes"], cases):
                w.writerow([r["method"], c["level"], c["text"], " | ".join(c["accept"]) or "(orphan)",
                            o["pred"], f"{o['best']:.4f}", "" if o["top1"] is None else int(o["top1"])])
    print(f"\n  Results: {os.path.join(args.out, 'paraphrase_results.md')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
