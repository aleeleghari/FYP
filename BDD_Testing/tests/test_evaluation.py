"""Sprint 9 tests — evaluation.py (NFR-001 / NFR-002)."""

import os

import pytest

import gauge_parser as gp
import evaluation as ev
from evaluation import Metrics, prf, evaluate_mapping, evaluate_smells, compare_tools
from mapping_engine import TraceabilityMatrix, TraceLink


# ---------------- metric math ----------------
def test_prf_math():
    m = prf(tp=8, fp=2, fn=2)
    assert m.precision == 0.8
    assert m.recall == 0.8
    assert round(m.f1, 3) == 0.8


def test_prf_zero_division_safe():
    m = prf(0, 0, 0)
    assert m.precision == 0.0 and m.recall == 0.0 and m.f1 == 0.0


# ---------------- mapping evaluation ----------------
def _matrix():
    m = TraceabilityMatrix(threshold=0.5)
    m.links = [
        TraceLink("c.spec", "S", "Add <a> and <b> to get <result>", 3,
                  matched_function="add", score=1.0, confidence=0.5, orphaned=False),
        TraceLink("c.spec", "S", "Weird step", 4,
                  matched_function="subtract", score=0.3, confidence=0.0, orphaned=True),
    ]
    return m


def test_evaluate_mapping_accuracy():
    gt = [
        {"spec_file": "c.spec", "step_text": "Add <a> and <b> to get <result>", "expected_impl": "add"},
        {"spec_file": "c.spec", "step_text": "Weird step", "expected_impl": "orphan"},
    ]
    res = evaluate_mapping(_matrix(), gt)
    assert res["accuracy"] == 1.0
    assert res["correct"] == 2 and res["total"] == 2


def test_evaluate_mapping_counts_wrong_and_missing():
    gt = [
        {"spec_file": "c.spec", "step_text": "Add <a> and <b> to get <result>", "expected_impl": "multiply"},
        {"spec_file": "c.spec", "step_text": "Does not exist", "expected_impl": "add"},
    ]
    res = evaluate_mapping(_matrix(), gt)
    assert res["accuracy"] == 0.0   # wrong impl + step not found


# ---------------- smell evaluation ----------------
def test_evaluate_smells_prf():
    detected = [
        {"file": "e.spec", "line": 4, "smell": "Hard-Coded Data"},   # TP
        {"file": "e.spec", "line": 4, "smell": "Insufficient Waits"},# FP (annotated line, not gold)
        {"file": "e.spec", "line": 7, "smell": "Unclear Assertions"},# TP
        {"file": "e.spec", "line": 99, "smell": "Whatever"},         # ignored (not annotated)
    ]
    gt = {"spec_file": "e.spec", "annotations": [
        {"line": 4, "types": ["Hard-Coded Data"]},
        {"line": 7, "types": ["Unclear Assertions"]},
        {"line": 10, "types": []},
    ]}
    res = evaluate_smells(detected, gt)
    assert res["tp"] == 2
    assert res["fp"] == 1        # Insufficient Waits on line 4
    assert res["fn"] == 0
    assert res["recall"] == 1.0


# ---------------- tool comparison scaffold ----------------
def test_compare_tools():
    ours = {"Orphaned Step": 5, "Hard-Coded Data": 3, "Weak Step Mapping": 2}
    theirs = {"Hard-Coded Data": 4, "Ambiguous Steps": 1}
    cmp = compare_tools(ours, theirs)
    assert cmp["our_total"] == 10
    assert cmp["their_total"] == 5
    assert cmp["shared_types"] == ["Hard-Coded Data"]
    assert "Orphaned Step" in cmp["only_ours"]
    assert "Ambiguous Steps" in cmp["only_BDD-SpecTest"]


# ---------------- ground-truth file + end-to-end ----------------
def test_ground_truth_file_loads(project_root):
    gt = ev.load_ground_truth(os.path.join(project_root, "ground_truth", "eval_set.json"))
    assert gt["mapping"] and gt["smells"]


def test_run_evaluation_meets_targets(project_root):
    res = ev.run_evaluation(project_root)   # deterministic tfidf
    # NFR-001: mapping accuracy on the unambiguous ground truth
    assert res["mapping"]["accuracy"] >= 0.85, res["mapping"]
    # NFR-002: smells on the annotated eval spec
    smells = res["smells"]
    # both planted smells recovered
    assert ("Hard-Coded Data" in {t for _, t in
            [tuple(x) for x in smells["true_positives"]]})
    assert smells["recall"] == 1.0
    assert smells["f1"] >= 0.8
