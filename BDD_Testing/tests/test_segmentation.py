"""Sprint 5 tests — segmentation.py (FR-007)."""

import os

import pytest

import gauge_parser as gp
from segmentation import (Segmenter, SegmentConfig, SEGMENTS,
                          USER_ACTION, SYSTEM_ACTION, SYSTEM_RESPONSE, NOT_IDENTIFIED)
from feature_extractor import FeatureExtractor
from mapping_engine import MappingEngine


@pytest.fixture
def seg():
    # word-list path (no model) — deterministic
    return Segmenter(nlp=None)


# ---------------- core rules ----------------
def test_assertion_is_system_response(seg):
    assert seg.segment("Check that search results are displayed") == SYSTEM_RESPONSE
    assert seg.segment("Verify the order confirmation appears") == SYSTEM_RESPONSE


def test_hedge_is_not_identified(seg):
    assert seg.segment("Maybe click on some filters and perhaps sort") == NOT_IDENTIFIED


def test_action_verb_is_user_action(seg):
    assert seg.segment("Add <a> and <b> to get <result>") == USER_ACTION
    assert seg.segment("Enter the product name") == USER_ACTION


def test_human_agent_is_user_action(seg):
    assert seg.segment("The customer reviews the invoice") == USER_ACTION


def test_system_agent_is_system_action(seg):
    assert seg.segment("The system persists the record") == SYSTEM_ACTION


def test_keyword_fallback(seg):
    assert seg.segment("condition holds", keyword="when") == USER_ACTION
    assert seg.segment("condition holds", keyword="given") == SYSTEM_ACTION
    assert seg.segment("condition holds", keyword="then") == SYSTEM_RESPONSE


def test_not_identified_default(seg):
    assert seg.segment("The frobnicator whirs quietly") == NOT_IDENTIFIED
    assert seg.segment("") == NOT_IDENTIFIED


# ---------------- report worked example (shopping.spec) ----------------
def test_worked_example_cases(seg):
    assert seg.segment("then enter product name and click the search button") == USER_ACTION
    assert seg.segment(
        "Check that search results are displayed and verify approximately 25 products"
    ) == SYSTEM_RESPONSE
    assert seg.segment(
        "Maybe click on some filters and perhaps sort by price depending on preference"
    ) == NOT_IDENTIFIED


# ---------------- config (FR-007-06) ----------------
def test_keyword_override_from_dict():
    cfg = SegmentConfig.from_dict({"keyword_overrides": {"then": SYSTEM_ACTION}})
    s = Segmenter(nlp=None, config=cfg)
    assert s.segment("condition holds", keyword="then") == SYSTEM_ACTION


def test_custom_agent_from_dict():
    default = Segmenter(nlp=None)
    assert default.segment("The robot responds") == NOT_IDENTIFIED
    cfg = SegmentConfig.from_dict({"system_agents": ["robot"]})
    custom = Segmenter(nlp=None, config=cfg)
    assert custom.segment("The robot responds") == SYSTEM_ACTION


def test_config_from_yaml_file(tmp_path):
    p = tmp_path / "seg.yaml"
    p.write_text("keyword_overrides:\n  when: System Response\n", encoding="utf-8")
    s = Segmenter(nlp=None, config=SegmentConfig.from_file(str(p)))
    assert s.segment("do a thing", keyword="when") == SYSTEM_RESPONSE


def test_config_from_json_file(tmp_path):
    import json
    p = tmp_path / "seg.json"
    p.write_text(json.dumps({"action_verbs": ["frobnicate"]}), encoding="utf-8")
    s = Segmenter(nlp=None, config=SegmentConfig.from_file(str(p)))
    assert s.segment("Frobnicate the widget") == USER_ACTION


# ---------------- spaCy dependency path ----------------
@pytest.fixture(scope="module")
def spacy_seg():
    s = Segmenter(load_model=True)  # en_core_web_sm
    if s.nlp is None:
        pytest.skip("spaCy model not available")
    return s


def test_dependency_subject_agent(spacy_seg):
    assert spacy_seg.segment("The user logs into the account") == USER_ACTION
    assert spacy_seg.segment("The application stores the session") == SYSTEM_ACTION


# ---------------- project labeling + mapping passthrough ----------------
def test_segment_project_counts(project_root, seg):
    project = gp.load_project(project_root)
    counts = seg.segment_project(project)
    assert set(counts.keys()) == set(SEGMENTS)
    assert sum(counts.values()) == len(project.all_spec_steps)
    # every step now carries a label
    assert all(step.segment in SEGMENTS for _, _, step in project.all_spec_steps)


def test_segment_flows_into_traceability(project_root):
    project = gp.load_project(project_root)
    Segmenter(nlp=None).segment_project(project)
    engine = MappingEngine(extractor=FeatureExtractor(nlp=None),
                           threshold=0.5, representation="tfidf")
    matrix = engine.map_project(project)
    add_links = [l for l in matrix.links if l.step_text.startswith("Add <a>")]
    assert add_links and add_links[0].segment == USER_ACTION
    # to_row exposes the Segment column (FR-007-04)
    assert "segment" in matrix.links[0].to_row()
