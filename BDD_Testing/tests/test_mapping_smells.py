"""Sprint 6 tests — mapping_smells.py (FR-005)."""

import pytest

import gauge_parser as gp
from feature_extractor import FeatureExtractor
from mapping_engine import MappingEngine, TraceabilityMatrix, TraceLink
from segmentation import Segmenter
import mapping_smells as ms

REQUIRED_KEYS = {"file", "scenario", "line", "step_text", "smell",
                 "matched_text", "exact_fix", "segment"}


def _matrix():
    m = TraceabilityMatrix(threshold=0.5)
    m.links = [
        TraceLink("a.spec", "S1", "Add one and two", 3, segment="User Action",
                  matched_function="add", matched_step_text="Add <a> and <b>",
                  matched_file="c.py", score=0.95, confidence=0.4, orphaned=False),
        TraceLink("a.spec", "S1", "Vague gibberish step", 4, segment="Not Identified",
                  matched_function="add", matched_step_text="Add <a> and <b>",
                  matched_file="c.py", score=0.20, confidence=0.0, orphaned=True),
        TraceLink("a.spec", "S2", "Log in with the account", 8, segment="User Action",
                  matched_function="logout", matched_step_text="Log out the customer",
                  matched_file="auth.py", score=0.55, confidence=0.1, orphaned=False),
    ]
    m.unmapped_impls = [gp.StepImpl("Multiply <a> and <b>", "multiply", ["a", "b"], "c.py", 12)]
    return m


# ---------------- individual detectors ----------------
def test_orphaned_step_detected():
    rows = ms.detect_orphaned_steps(_matrix())
    assert len(rows) == 1
    assert rows[0]["smell"] == "Orphaned Step"
    assert rows[0]["step_text"] == "Vague gibberish step"
    assert rows[0]["segment"] == "Not Identified"


def test_weak_mapping_detected():
    rows = ms.detect_weak_mappings(_matrix())
    # score 0.55 < 0.65 is weak; score 0.95 is not; orphan (0.20) excluded.
    assert len(rows) == 1
    assert rows[0]["smell"] == "Weak Step Mapping"
    assert rows[0]["step_text"] == "Log in with the account"


def test_unmapped_implementation_detected():
    rows = ms.detect_unmapped_implementations(_matrix())
    assert len(rows) == 1
    assert rows[0]["smell"] == "Unmapped Step Implementation"
    assert rows[0]["matched_text"] == "multiply"
    assert rows[0]["file"] == "c.py"


def test_combined_mapping_smells_and_schema():
    rows = ms.detect_mapping_smells(_matrix())
    assert len(rows) == 3
    for r in rows:
        assert REQUIRED_KEYS <= set(r.keys())
    types = {r["smell"] for r in rows}
    assert types == {"Orphaned Step", "Weak Step Mapping", "Unmapped Step Implementation"}


def test_weak_score_threshold_configurable():
    assert ms.detect_weak_mappings(_matrix(), weak_score=0.5) == []  # nothing below 0.5 (non-orphan)


# ---------------- segment enrichment ----------------
def test_enrich_with_segments(project_root):
    project = gp.load_project(project_root)
    Segmenter(nlp=None).segment_project(project)
    # a detector-style row anchored to a real step line
    spec = next(s for s in project.specs if s.name == "calculator.spec")
    add_step = next(st for st in spec.all_steps if st.text.startswith("Add <a>"))
    rows = [{"file": "calculator.spec", "line": add_step.line_no, "smell": "X"}]
    ms.enrich_with_segments(rows, project)
    assert rows[0]["segment"] == add_step.segment
    assert rows[0]["segment"]  # non-empty


# ---------------- pipeline integration ----------------
@pytest.fixture(scope="module")
def det_pipeline(project_root):
    """Run the mapping pipeline deterministically (tfidf, no model)."""
    seg = Segmenter(nlp=None)
    engine = MappingEngine(extractor=FeatureExtractor(nlp=None),
                           threshold=0.5, representation="tfidf")
    return ms.run_mapping_pipeline(project_root, segmenter=seg, engine=engine)


def test_pipeline_produces_mapping_smells(det_pipeline):
    smells = det_pipeline["mapping_smells"]
    assert smells
    types = {s["smell"] for s in smells}
    # a real corpus produces orphans and unmapped impls at minimum
    assert "Orphaned Step" in types
    assert "Unmapped Step Implementation" in types
    assert all(REQUIRED_KEYS <= set(s.keys()) for s in smells)


def test_pipeline_segment_counts(det_pipeline):
    counts = det_pipeline["segment_counts"]
    project = det_pipeline["project"]
    assert sum(counts.values()) == len(project.all_spec_steps)


def test_full_analysis_merges_detector_and_mapping(project_root):
    seg = Segmenter(nlp=None)
    engine = MappingEngine(extractor=FeatureExtractor(nlp=None),
                           threshold=0.5, representation="tfidf")
    res = ms.full_analysis(project_root, segmenter=seg, engine=engine)
    assert res["detector_smells"], "expected single-level detector smells"
    assert res["mapping_smells"], "expected mapping-level smells"
    # merged output = detector + mapping
    assert len(res["all_smells"]) == len(res["detector_smells"]) + len(res["mapping_smells"])
    # detector rows were segment-enriched (at least some carry a label)
    assert any(r.get("segment") for r in res["detector_smells"])
    # mapping smell types present in the merged set
    merged_types = {r["smell"] for r in res["all_smells"]}
    assert "Orphaned Step" in merged_types
