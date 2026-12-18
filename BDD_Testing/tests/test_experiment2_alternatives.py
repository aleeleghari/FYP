"""Tests for the Experiment 2 replacements: LLM-annotator study and seeded benchmark."""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("experiments/annotation", "experiments/seeded"):
    p = os.path.join(ROOT, sub)
    if p not in sys.path:
        sys.path.insert(0, p)

import llm_study  # noqa: E402
import run_seeded  # noqa: E402
from common import NO_IMPL, NOT_APPLICABLE  # noqa: E402


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


# ------------------------------------------------------------ llm_study
def test_read_labels_accepts_valid_rows(tmp_path):
    path = _write(tmp_path, "l.csv", "id,codes,impl,notes\nT1,S01;S23,Log out,\nT2,none,n/a,\n")
    targets = {"T1": ["Log out"], "T2": []}
    out, errors = llm_study.read_labels(path, {"T1", "T2"}, lambda rid: targets[rid])
    assert errors == []
    assert out == {"T1": ("S01;S23", "Log out"), "T2": ("none", NOT_APPLICABLE)}


def test_read_labels_rejects_bad_code_unknown_impl_and_missing_ids(tmp_path):
    path = _write(tmp_path, "l.csv", "id,codes,impl,notes\nT1,S99,Fly away,\n")
    out, errors = llm_study.read_labels(path, {"T1", "T2"}, lambda rid: ["Log out"])
    text = " ".join(errors)
    assert "S99" in text and "Fly away" in text and "missing" in text


def test_read_labels_allows_no_implementation(tmp_path):
    path = _write(tmp_path, "l.csv", f"id,codes,impl,notes\nT1,none,{NO_IMPL},\n")
    out, errors = llm_study.read_labels(path, {"T1"}, lambda rid: ["Log out"])
    assert errors == [] and out["T1"][1] == NO_IMPL


def test_definitions_cover_all_codes():
    md = llm_study.definitions_md()
    assert "| S01 |" in md and "| S34 |" in md


# ------------------------------------------------------------ seeded benchmark
def _cases(tmp_path, cases):
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(cases), encoding="utf-8")
    return str(path)


def test_seeded_scoring_counts_hits_misses_and_false_alarms(tmp_path):
    cases = [
        {"id": "C1", "text": "Wait for 30 seconds", "kind": "positive", "planted": "S24", "expected": ["S24"]},
        {"id": "C2", "text": "Check if the order is shipped", "kind": "near_miss", "planted": "S07", "expected": []},
        {"id": "C3", "text": "Open the account summary for <customer>", "kind": "clean", "planted": None, "expected": []},
    ]
    loaded, digest = run_seeded.load_cases(_cases(tmp_path, cases))
    assert len(digest) == 64
    got = run_seeded.detect(loaded)
    assert "Insufficient Waits" in got["C1"]                  # planted smell found
    assert "Conditional Steps" not in got["C2"]               # "check if" is a check
    s = run_seeded.score(loaded, got)
    assert s["planted_recall"]["n"] == 1
    assert s["near_miss_false_alarms"]["n"] == 1
    assert s["clean_steps_flagged"]["n"] == 1


def test_seeded_rejects_unknown_codes(tmp_path):
    import pytest
    path = _cases(tmp_path, [{"id": "C1", "text": "x", "kind": "positive", "planted": "S77", "expected": ["S77"]}])
    with pytest.raises(ValueError):
        run_seeded.load_cases(path)
