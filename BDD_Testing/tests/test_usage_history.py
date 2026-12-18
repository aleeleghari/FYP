"""Sprint 8 tests — usage_history.py (FR-008)."""

import json

import pytest

from usage_history import HistoryManager, SessionRecord, build_session_record


def _rec(project, smells_by_type, total_smells, ts, steps=100, sid=None):
    r = SessionRecord(project_path=project, total_steps=steps,
                      total_smells=total_smells, smells_by_type=smells_by_type,
                      mapping_accuracy=45.0, duration_seconds=1.2)
    r.timestamp = ts
    if sid:
        r.session_id = sid
    return r


@pytest.fixture
def mgr(tmp_path):
    return HistoryManager(str(tmp_path / "history.json"))


# ---------------- record + load (FR-008-01/02/07) ----------------
def test_record_and_load_roundtrip(mgr):
    assert mgr.record_session(_rec("projA", {"Orphaned Step": 3}, 3, "2026-01-01T10:00:00"))
    sessions = mgr.load_sessions()
    assert len(sessions) == 1
    s = sessions[0]
    for key in ("session_id", "analyst_id", "project_path", "timestamp",
                "total_steps", "total_smells", "smells_by_type",
                "mapping_accuracy", "duration_seconds"):
        assert key in s


def test_history_is_human_readable_json(mgr):
    mgr.record_session(_rec("projA", {"X": 1}, 1, "2026-01-01T10:00:00"))
    text = open(mgr.path, encoding="utf-8").read()
    assert text.lstrip().startswith("[")     # a JSON array, indented
    json.loads(text)


# ---------------- never auto-delete + ordering (FR-008-03/06) ----------------
def test_appends_never_delete_and_view_newest_first(mgr):
    mgr.record_session(_rec("projA", {"X": 1}, 1, "2026-01-01T10:00:00", sid="old"))
    mgr.record_session(_rec("projA", {"X": 2}, 2, "2026-01-02T10:00:00", sid="new"))
    assert len(mgr.load_sessions()) == 2          # first record still present
    view = mgr.list_sessions("projA")
    assert [s["session_id"] for s in view] == ["new", "old"]   # newest first


# ---------------- filter by smell (FR-008-04) ----------------
def test_filter_by_smell(mgr):
    mgr.record_session(_rec("projA", {"Orphaned Step": 2}, 2, "2026-01-01T10:00:00", sid="a"))
    mgr.record_session(_rec("projA", {"Ambiguous Step": 1}, 1, "2026-01-02T10:00:00", sid="b"))
    hits = mgr.filter_by_smell("Orphaned Step")
    assert [s["session_id"] for s in hits] == ["a"]
    assert mgr.filter_by_smell("Nonexistent Smell") == []


# ---------------- trend (FR-008-05) ----------------
def test_trend_delta(mgr):
    mgr.record_session(_rec("projA", {"X": 10}, 10, "2026-01-01T10:00:00"))
    mgr.record_session(_rec("projA", {"X": 6}, 6, "2026-01-02T10:00:00"))
    t = mgr.trend("projA")
    assert t["delta"] == -4
    assert t["direction"] == "decreased"
    assert t["latest_smells"] == 6 and t["previous_smells"] == 10


def test_trend_needs_two_sessions(mgr):
    mgr.record_session(_rec("projA", {"X": 1}, 1, "2026-01-01T10:00:00"))
    assert mgr.trend("projA") is None
    assert mgr.trend("otherProj") is None


def test_trend_is_per_project(mgr):
    mgr.record_session(_rec("projA", {}, 5, "2026-01-01T10:00:00"))
    mgr.record_session(_rec("projB", {}, 99, "2026-01-01T11:00:00"))
    mgr.record_session(_rec("projA", {}, 8, "2026-01-02T10:00:00"))
    t = mgr.trend("projA")
    assert t["delta"] == 3          # only projA sessions considered


# ---------------- clear (FR-008-06) ----------------
def test_clear_requires_confirmation(mgr):
    mgr.record_session(_rec("projA", {}, 1, "2026-01-01T10:00:00"))
    assert mgr.clear(confirm=False) is False
    assert len(mgr.load_sessions()) == 1          # untouched
    assert mgr.clear(confirm=True) is True
    assert mgr.load_sessions() == []


# ---------------- robustness (UC-008 alternate flows) ----------------
def test_corrupt_history_recovers(mgr):
    with open(mgr.path, "w", encoding="utf-8") as f:
        f.write("{ this is : not valid json ]")
    assert mgr.load_sessions() == []              # tolerant, no crash
    import os
    assert os.path.exists(mgr.path + ".broken")   # backed up once
    # subsequent recording works on a fresh file
    assert mgr.record_session(_rec("projA", {}, 1, "2026-01-03T10:00:00"))
    assert len(mgr.load_sessions()) == 1


def test_non_writable_dir_is_non_fatal(tmp_path):
    # Point the history at a path whose parent is a FILE -> makedirs fails.
    blocker = tmp_path / "iamafile"
    blocker.write_text("x", encoding="utf-8")
    mgr = HistoryManager(str(blocker / "history.json"))
    assert mgr.record_session(_rec("projA", {}, 1, "2026-01-01T10:00:00")) is False  # no crash


# ---------------- build_session_record from a report summary ----------------
def test_build_session_record_from_summary():
    summary = {"total_steps": 207, "total_smells": 483,
               "smells_by_type": {"Orphaned Step": 178}, "mapping_coverage": 14.0}
    rec = build_session_record(summary, project_path="/x", analyst_id="ali",
                               duration_seconds=3.5)
    assert rec.total_steps == 207
    assert rec.total_smells == 483
    assert rec.mapping_accuracy == 14.0
    assert rec.analyst_id == "ali"
    assert rec.smells_by_type["Orphaned Step"] == 178
    assert rec.session_id and rec.timestamp


# ---------------- generate_reports integration hook ----------------
def test_generate_reports_records_history(project_root, tmp_path):
    import report_generator as rg
    from segmentation import Segmenter
    from mapping_engine import MappingEngine
    from feature_extractor import FeatureExtractor

    hist = str(tmp_path / "history.json")
    rg.generate_reports(
        root=project_root, output_dir=str(tmp_path),
        segmenter=Segmenter(nlp=None),
        engine=MappingEngine(extractor=FeatureExtractor(nlp=None), representation="tfidf"),
        print_summary=False, record_history=True, history_path=hist, analyst_id="tester")
    sessions = HistoryManager(hist).load_sessions()
    assert len(sessions) == 1
    assert sessions[0]["analyst_id"] == "tester"
    assert sessions[0]["total_steps"] > 0
