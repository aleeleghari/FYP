"""Sprint 7 tests — report_generator.py (FR-006)."""

import csv
import os

import pytest

import gauge_parser as gp
from feature_extractor import FeatureExtractor
from mapping_engine import MappingEngine, TraceabilityMatrix, TraceLink
from segmentation import Segmenter
import report_generator as rg


def _matrix():
    m = TraceabilityMatrix(threshold=0.5)
    m.links = [
        TraceLink("a.spec", "S1", "Add one and two", 3, segment="User Action",
                  matched_function="add", matched_step_text="Add <a> and <b>",
                  matched_file="c.py", score=0.95, confidence=0.4, orphaned=False),
        TraceLink("a.spec", "S1", "Vague step", 4, segment="Not Identified",
                  matched_function="add", score=0.20, confidence=0.0, orphaned=True),
    ]
    m.unmapped_impls = [gp.StepImpl("Multiply <a> and <b>", "multiply", ["a", "b"], "c.py", 12)]
    return m


def _smells():
    return [
        {"file": "a.spec", "scenario": "S1", "segment": "User Action", "line": 3,
         "smell": "Ambiguous Step", "step_text": "Add one and two",
         "matched_text": "some", "exact_fix": "Use a concrete value."},
        {"file": "a.spec", "scenario": "S1", "segment": "Not Identified", "line": 4,
         "smell": "Orphaned Step", "step_text": "Vague step",
         "matched_text": "n/a", "exact_fix": "Add a matching @step."},
        {"file": "a.spec", "scenario": "S1", "segment": "User Action", "line": 5,
         "smell": "Long Step Name", "step_text": "x" * 130,
         "matched_text": "", "exact_fix": "Split the step."},
    ]


# ---------------- severity ----------------
def test_severity_mapping():
    assert rg.severity_for("Orphaned Step") == "High"
    assert rg.severity_for("Long Step Name") == "Low"
    assert rg.severity_for("Weak Step Mapping") == "Medium"   # default bucket


def test_safe_neutralizes_formula():
    assert rg._safe("=1+2").startswith("'")
    assert rg._safe("normal") == "normal"


# ---------------- traceability report ----------------
def test_traceability_report_written(tmp_path):
    p = rg.write_traceability_report(_matrix(), str(tmp_path / "trace.csv"))
    assert os.path.isfile(p)
    with open(p, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    assert rows[0] == rg.TRACE_HEADER
    assert len(rows) == 1 + 2                # header + 2 links
    # orphaned row has empty mapped implementation, MAPPED row does not
    data = {r[4]: r for r in rows[1:]}       # keyed by Step Text
    assert data["Vague step"][-1] == "ORPHANED"
    assert data["Add one and two"][-1] == "MAPPED"


# ---------------- smell report ----------------
def test_smell_report_has_severity_and_refactoring(tmp_path):
    p = rg.write_smell_report(_smells(), str(tmp_path / "smells.csv"))
    with open(p, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    assert rows[0] == rg.SMELL_HEADER
    assert len(rows) == 1 + 3
    # header index of Severity / Refactoring Proposal
    sev_i = rg.SMELL_HEADER.index("Severity")
    ref_i = rg.SMELL_HEADER.index("Refactoring Proposal")
    by_type = {r[rg.SMELL_HEADER.index("Smell Type")]: r for r in rows[1:]}
    assert by_type["Orphaned Step"][sev_i] == "High"
    assert by_type["Long Step Name"][sev_i] == "Low"
    assert by_type["Ambiguous Step"][ref_i] == "Use a concrete value."


# ---------------- CLI summary ----------------
def test_build_cli_summary_counts():
    summary = rg.build_cli_summary(_matrix(), _smells())
    assert summary["total_steps"] == 2
    assert summary["mapped"] == 1 and summary["orphaned"] == 1
    assert summary["mapping_coverage"] == 50.0
    assert summary["total_smells"] == 3
    assert summary["smells_by_type"]["Ambiguous Step"] == 1
    assert summary["smells_by_severity"]["High"] == 1
    assert summary["smells_by_segment"]["User Action"] == 2


def test_format_cli_summary_smoke():
    text = rg.format_cli_summary(rg.build_cli_summary(_matrix(), _smells()))
    assert "Mapping coverage" in text
    assert "Smells by type" in text


# ---------------- orchestration (deterministic) ----------------
def test_generate_reports_end_to_end(project_root, tmp_path):
    seg = Segmenter(nlp=None)
    engine = MappingEngine(extractor=FeatureExtractor(nlp=None),
                           threshold=0.5, representation="tfidf")
    out = rg.generate_reports(root=project_root, output_dir=str(tmp_path),
                              segmenter=seg, engine=engine, print_summary=False)
    assert os.path.isfile(out["traceability_path"])
    assert os.path.isfile(out["smell_report_path"])
    assert out["summary"]["total_steps"] > 0
    assert out["summary"]["total_smells"] > 0
    # traceability covers every spec step
    with open(out["traceability_path"], newline="", encoding="utf-8-sig") as f:
        trace_rows = list(csv.reader(f))
    project = gp.load_project(project_root)
    assert len(trace_rows) - 1 == len(project.all_spec_steps)
