"""
evaluation.py — Evaluation Suite (NFR-001 / NFR-002).

Measures the system against a hand-labeled ground truth:

  - Mapping accuracy (NFR-001, target >= 85%): fraction of annotated spec steps
    whose mapped implementation equals the expected one (or that are correctly
    orphaned).
  - Smell detection precision / recall / F1 (NFR-002, target F1 >= 0.80):
    computed over the annotated lines only (a bounded evaluation — we only score
    lines a human labeled, so unlabeled lines neither help nor hurt).

Also provides a comparison scaffold (`compare_tools`) for benchmarking our
smell-type coverage against another tool such as BDD-SpecTest: plug the other
tool's per-type counts in and it reports shared / unique smell types.

Ground truth format: see ground_truth/eval_set.json.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

from mapping_engine import TraceabilityMatrix


@dataclass
class Metrics:
    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if (self.tp + self.fp) else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if (self.tp + self.fn) else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {"tp": self.tp, "fp": self.fp, "fn": self.fn,
                "precision": round(self.precision, 4),
                "recall": round(self.recall, 4),
                "f1": round(self.f1, 4)}


def prf(tp: int, fp: int, fn: int) -> Metrics:
    return Metrics(tp, fp, fn)


# ---------------- Inter-annotator agreement ----------------
def cohen_kappa(labels_a: List[Any], labels_b: List[Any]) -> float:
    """Cohen's kappa for two annotators labelling the same items.

    kappa = (p_o - p_e) / (1 - p_e): observed agreement corrected for the
    agreement expected by chance from each annotator's label frequencies.
    1 = perfect, 0 = chance level, < 0 = worse than chance. Works for binary
    and multi-class labels. When both annotators use a single identical label
    for everything (p_e = 1), agreement is perfect but kappa is undefined;
    1.0 is returned for identical lists and 0.0 otherwise.
    """
    if len(labels_a) != len(labels_b):
        raise ValueError("annotators must label the same number of items")
    n = len(labels_a)
    if n == 0:
        return float("nan")
    p_o = sum(1 for a, b in zip(labels_a, labels_b) if a == b) / n
    cats = set(labels_a) | set(labels_b)
    p_e = sum((labels_a.count(c) / n) * (labels_b.count(c) / n) for c in cats)
    if p_e >= 1.0:
        return 1.0 if p_o == 1.0 else 0.0
    return (p_o - p_e) / (1 - p_e)


def kappa_label(k: float) -> str:
    """Landis & Koch (1977) verbal scale for kappa."""
    if k != k:
        return "n/a"
    if k < 0:
        return "poor"
    for limit, name in ((0.20, "slight"), (0.40, "fair"), (0.60, "moderate"),
                        (0.80, "substantial")):
        if k <= limit:
            return name
    return "almost perfect"


def load_ground_truth(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    if path.lower().endswith((".yaml", ".yml")):
        import yaml
        return yaml.safe_load(text) or {}
    return json.loads(text)


# ---------------- Mapping accuracy (NFR-001) ----------------
def evaluate_mapping(matrix: TraceabilityMatrix,
                     mapping_gt: List[Dict[str, Any]]) -> Dict[str, Any]:
    index = {(l.spec_file, l.step_text): l for l in matrix.links}
    correct = 0
    details = []
    for gt in mapping_gt:
        key = (gt["spec_file"], gt["step_text"])
        link = index.get(key)
        expected = gt["expected_impl"]
        if link is None:
            ok, actual = False, "(step not found)"
        elif expected == "orphan":
            ok, actual = link.orphaned, ("orphan" if link.orphaned else link.matched_function)
        else:
            ok = (not link.orphaned) and (link.matched_function == expected)
            actual = "orphan" if link.orphaned else link.matched_function
        correct += int(ok)
        details.append({"spec_file": gt["spec_file"], "step_text": gt["step_text"],
                        "expected": expected, "actual": actual, "correct": ok})
    total = len(mapping_gt)
    return {
        "accuracy": round(correct / total, 4) if total else 0.0,
        "correct": correct,
        "total": total,
        "details": details,
    }


# ---------------- Smell P/R/F1 (NFR-002) ----------------
def evaluate_smells(detected_rows: List[Dict[str, Any]],
                    smell_gt: Dict[str, Any]) -> Dict[str, Any]:
    spec_file = smell_gt["spec_file"]
    annotations = smell_gt.get("annotations", [])
    annotated_lines: Set[int] = {int(a["line"]) for a in annotations}
    gold: Set[Tuple[int, str]] = {
        (int(a["line"]), t) for a in annotations for t in a.get("types", [])
    }
    pred: Set[Tuple[int, str]] = {
        (int(r.get("line")), r.get("smell"))
        for r in detected_rows
        if r.get("file") == spec_file
        and isinstance(r.get("line"), int)
        and int(r.get("line")) in annotated_lines
    }
    tp = gold & pred
    fp = pred - gold
    fn = gold - pred
    m = prf(len(tp), len(fp), len(fn))
    result = m.to_dict()
    result.update({
        "true_positives": sorted(tp),
        "false_positives": sorted(fp),
        "false_negatives": sorted(fn),
    })
    return result


# ---------------- Tool comparison scaffold (BDD-SpecTest) ----------------
def compare_tools(ours_by_type: Dict[str, int],
                  theirs_by_type: Dict[str, int],
                  other_name: str = "BDD-SpecTest") -> Dict[str, Any]:
    ours = set(ours_by_type)
    theirs = set(theirs_by_type)
    return {
        "other_tool": other_name,
        "our_total": sum(ours_by_type.values()),
        "their_total": sum(theirs_by_type.values()),
        "shared_types": sorted(ours & theirs),
        "only_ours": sorted(ours - theirs),
        f"only_{other_name}": sorted(theirs - ours),
    }


# ---------------- Orchestration ----------------
def run_evaluation(project_root: str, gt_path: str = None,
                   representation: str = "tfidf",
                   threshold: float = 0.5) -> Dict[str, Any]:
    """Evaluate mapping + smells against the ground-truth file. Uses the
    deterministic tfidf representation by default (exact-text ground-truth
    mappings score 1.0 without needing embeddings)."""
    import gauge_parser as gp
    import smell_analysis as sa
    from feature_extractor import FeatureExtractor
    from mapping_engine import MappingEngine

    if gt_path is None:
        gt_path = os.path.join(project_root, "ground_truth", "eval_set.json")
    gt = load_ground_truth(gt_path)

    # mapping
    project = gp.load_project(project_root)
    engine = MappingEngine(extractor=FeatureExtractor(nlp=None),
                           threshold=threshold, representation=representation)
    matrix = engine.map_project(project)
    mapping_result = evaluate_mapping(matrix, gt.get("mapping", []))

    # smells (on the annotated eval spec)
    smell_gt = gt.get("smells", {})
    smell_result = {}
    if smell_gt:
        spec_path = os.path.join(os.path.dirname(gt_path), smell_gt["spec_file"])
        detected = sa.analyze_text(smell_gt["spec_file"], gp.read_text(spec_path))
        smell_result = evaluate_smells(detected, smell_gt)

    return {"mapping": mapping_result, "smells": smell_result}


def format_evaluation(result: Dict[str, Any]) -> str:
    m = result.get("mapping", {})
    s = result.get("smells", {})
    lines = [
        "=" * 56,
        "  Evaluation vs. ground truth",
        "=" * 56,
        f"  Mapping accuracy (NFR-001 >=85%): "
        f"{m.get('accuracy', 0) * 100:.1f}%  ({m.get('correct')}/{m.get('total')})",
    ]
    if s:
        n_smells = s.get("tp", 0) + s.get("fn", 0)
        lines.append(f"  Smell F1 (NFR-002 >=0.80)        : {s.get('f1', 0):.2f}"
                     f"  (P {s.get('precision', 0):.2f} / R {s.get('recall', 0):.2f}, "
                     f"{n_smells} labelled smell(s))")
    # These built-in sets are SMOKE TESTS (a handful of items), not research
    # evidence. Say so in the output, so the numbers are never quoted bare.
    if (m.get("total") or 0) < 30 or (s and (s.get("tp", 0) + s.get("fn", 0)) < 30):
        lines += ["-" * 56,
                  "  NOTE: tiny ground truth - a smoke test, not evidence.",
                  "  For reportable numbers use experiments/ (paraphrase",
                  "  benchmark, annotated sample with Cohen's kappa)."]
    lines.append("=" * 56)
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    print(format_evaluation(run_evaluation(root)))
