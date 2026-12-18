"""Tests for the evaluation experiments (experiments/)."""

import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("experiments/annotation", "experiments/paraphrase"):
    p = os.path.join(ROOT, sub)
    if p not in sys.path:
        sys.path.insert(0, p)

from evaluation import cohen_kappa, kappa_label  # noqa: E402


# ---------------------------------------------------------------- kappa
def test_cohen_kappa_matches_hand_computation():
    # p_o = 0.75; p_e = 0.5*0.25 + 0.5*0.75 = 0.5 -> kappa = 0.5
    assert cohen_kappa([1, 1, 0, 0], [1, 0, 0, 0]) == pytest.approx(0.5)
    assert cohen_kappa(["a", "b", "c"], ["a", "b", "c"]) == pytest.approx(1.0)
    # systematic disagreement is worse than chance
    assert cohen_kappa([1, 0, 1, 0], [0, 1, 0, 1]) == pytest.approx(-1.0)


def test_cohen_kappa_edge_cases():
    assert cohen_kappa([0, 0, 0], [0, 0, 0]) == 1.0      # identical, p_e = 1
    with pytest.raises(ValueError):
        cohen_kappa([1], [1, 0])
    assert kappa_label(0.85) == "almost perfect"
    assert kappa_label(0.5) == "moderate"
    assert kappa_label(-0.1) == "poor"


# ---------------------------------------------------------- code parser
def test_parse_codes_accepts_codes_names_and_none():
    from common import CODES, parse_codes
    assert parse_codes("none") == set()
    assert parse_codes(None) == set()
    assert parse_codes("S01; s2") == {CODES["S01"], CODES["S02"]}
    assert parse_codes("ambiguous step, S01") == {"Ambiguous Step", CODES["S01"]}
    with pytest.raises(ValueError):
        parse_codes("S99")
    with pytest.raises(ValueError):
        parse_codes("Totally Made Up")


# ------------------------------------------------------ paraphrase study
def test_paraphrase_dataset_is_consistent():
    from run_paraphrase import load_cases
    data, targets, cases = load_cases()
    assert len(targets) == len(set(targets)) == 26
    assert sum(c["level"] == "negative" for c in cases) == len(data["negatives"])
    assert all(a in targets for c in cases for a in c["accept"])
    assert len(cases) == 26 * 4 + len(data["negatives"])


def test_ranking_ties_are_pessimistic_and_auc_is_correct():
    from run_paraphrase import auc, case_outcomes
    targets = ["x", "y"]
    cases = [{"accept": ["x"], "level": "light"}]
    tie = case_outcomes(np.array([[0.7, 0.7]]), targets, cases)[0]
    assert tie["top1"] is False and tie["rr"] == pytest.approx(0.5)
    win = case_outcomes(np.array([[0.8, 0.7]]), targets, cases)[0]
    assert win["top1"] is True
    assert auc([0.9, 0.8], [0.1, 0.2]) == 1.0
    assert auc([0.5], [0.5]) == 0.5


def test_string_baselines_on_identity_and_paraphrases():
    from run_paraphrase import evaluate, load_cases, score_edit, score_exact
    _, targets, cases = load_cases()
    q = [c["text"] for c in cases]
    exact = evaluate("exact", score_exact(q, targets), targets, cases, tool=False)
    assert exact["by_level"]["identity"]["top1"] == 1.0
    assert exact["by_level"]["heavy"]["top1"] == 0.0        # string match cannot follow rewording
    edit = evaluate("edit", score_edit(q, targets), targets, cases, tool=False)
    assert edit["by_level"]["identity"]["top1"] == 1.0
    assert 0.0 <= edit["acc_cv"] <= 1.0
    lo, hi = edit["by_level"]["paraphrased"]["top1_ci"]
    assert lo <= edit["by_level"]["paraphrased"]["top1"] <= hi


# --------------------------------------------- annotation study end-to-end
def _fill(path, labels):
    from openpyxl import load_workbook
    wb = load_workbook(path)
    ws = wb["Steps"]
    head = [c.value for c in ws[1]]
    ci, ii = head.index("Smell codes") + 1, head.index("Correct implementation") + 1
    for row in range(2, ws.max_row + 1):
        rid = ws.cell(row=row, column=1).value
        codes, impl = labels(rid, ws.cell(row=row, column=ii).value)
        ws.cell(row=row, column=ci).value = codes
        if impl is not None:
            ws.cell(row=row, column=ii).value = impl
    wb.save(path)


def test_annotation_workflow_sample_label_adjudicate_score(tmp_path):
    import sample_steps
    import score_annotations
    from openpyxl import load_workbook

    study, out = str(tmp_path / "study"), str(tmp_path / "results")
    assert sample_steps.main(["--n", "24", "--out", study]) == 0
    assert sample_steps.main(["--n", "24", "--out", study]) == 1      # refuses to overwrite labels
    for f in ("annotation_A.xlsx", "annotation_B.xlsx", "manifest.csv"):
        assert os.path.exists(os.path.join(study, f))

    # annotator A: everything clean; B: disagrees on the first step
    _fill(os.path.join(study, "annotation_A.xlsx"), lambda rid, impl: ("none", None))
    _fill(os.path.join(study, "annotation_B.xlsx"),
          lambda rid, impl: ("S05" if rid == "T0001" else "none", None))
    assert score_annotations.main(["--study", study, "--out", out, "--no-tool"]) == 0
    adj = os.path.join(study, "adjudication.xlsx")
    assert os.path.exists(adj)
    import json
    res = json.load(open(os.path.join(out, "annotation_results.json")))
    assert res["status"] == "provisional" and res["unresolved"] == 1

    # the team resolves the disagreement -> results become final and the tool is scored
    wb = load_workbook(adj)
    ws = wb.active
    head = [c.value for c in ws[1]]
    ws.cell(row=2, column=head.index("Final codes") + 1).value = "S05"
    wb.save(adj)
    assert score_annotations.main(["--study", study, "--out", out]) == 0
    res = json.load(open(os.path.join(out, "annotation_results.json")))
    assert res["status"] == "final"
    assert res["tool"]["all"]["n_items"] == 24
    assert 0.0 <= res["tool"]["all"]["micro"]["precision"] <= 1.0


def test_annotation_scorer_rejects_unknown_codes(tmp_path):
    import sample_steps
    import score_annotations
    study = str(tmp_path / "study")
    sample_steps.main(["--n", "6", "--out", study])
    _fill(os.path.join(study, "annotation_A.xlsx"), lambda rid, impl: ("S77", None))
    _fill(os.path.join(study, "annotation_B.xlsx"), lambda rid, impl: ("none", None))
    assert score_annotations.main(["--study", study, "--out", str(tmp_path), "--no-tool"]) == 2


# ------------------------------------------------- Deep (Sentence-BERT) mode
def test_sbert_mode_is_optional_and_maps_exact_steps():
    from mapping_engine import MappingEngine, default_threshold, sbert_available
    import gauge_parser as gp
    assert default_threshold("combined") == 0.5
    if not sbert_available():
        with pytest.raises(RuntimeError):
            MappingEngine(representation="sbert")
        return
    eng = MappingEngine(representation="sbert")
    assert eng.threshold == default_threshold("sbert") == 0.40
    impls = [gp.StepImpl("Add <a> and <b> to get <result>", "add"),
             gp.StepImpl("The word <word> has <count> vowels", "vowels")]
    items = [{"file": "x.spec", "text": "Add <a> and <b> to get <result>",
              "match_text": "Add <a> and <b> to get <result>", "line": 1},
             {"file": "x.spec", "text": "Upload a profile picture",
              "match_text": "Upload a profile picture", "line": 2}]
    m = eng.map_steps(items, impls)
    assert m.links[0].matched_function == "add" and m.links[0].score > 0.99
    assert m.links[1].orphaned
