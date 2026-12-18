"""Sprint 4 tests — mapping_engine.py (FR-004)."""

import pytest

import gauge_parser as gp
from feature_extractor import FeatureExtractor
from mapping_engine import MappingEngine, map_project_dir, TraceabilityMatrix


IMPLS = [
    gp.StepImpl("Add <a> and <b> to get <result>", "add", ["a", "b", "result"], "calc.py"),
    gp.StepImpl("Subtract <b> from <a> to get <result>", "subtract", ["a", "b", "result"], "calc.py"),
    gp.StepImpl("Login as name <name> and <password>", "login", ["name", "password"], "auth.py"),
    gp.StepImpl("Multiply <a> and <b> to get <result>", "multiply", ["a", "b", "result"], "calc.py"),
]


def _items(*texts):
    return [{"file": "t.spec", "scenario": "S", "text": t, "match_text": t, "line": i + 1}
            for i, t in enumerate(texts)]


@pytest.fixture
def det_engine():
    # TF-IDF representation on a no-model extractor: deterministic, exact-text
    # matches score ~1.0 without needing embeddings.
    return MappingEngine(extractor=FeatureExtractor(nlp=None),
                         threshold=0.5, representation="tfidf")


def test_exact_matches_map_to_correct_impl(det_engine):
    m = det_engine.map_steps(
        _items("Add <a> and <b> to get <result>",
               "Login as name <name> and <password>"),
        IMPLS)
    by_text = {l.step_text: l for l in m.links}
    assert by_text["Add <a> and <b> to get <result>"].matched_function == "add"
    assert by_text["Add <a> and <b> to get <result>"].orphaned is False
    assert by_text["Login as name <name> and <password>"].matched_function == "login"


def test_concept_used_as_mapping_target(det_engine):
    impls = [gp.StepImpl("Login as name <name> and <password>", "login", ["name", "password"], "auth.py")]
    concepts = [gp.Concept(name="Log in with customer name <name> and <password>",
                           params=["name", "password"],
                           sub_steps=["Login as name <name> and <password>"], file="Auth.cpt")]
    targets = impls + gp.concepts_as_impls(concepts)
    m = det_engine.map_steps(_items("Log in with customer name <name> and <password>"), targets)
    link = m.links[0]
    assert not link.orphaned
    assert link.matched_function == "(concept)"
    assert link.matched_file == "Auth.cpt"


def test_real_project_maps_some_steps_to_concepts(project_root):
    # end-to-end: concept resolution lets concept-call steps map instead of
    # falsely appearing orphaned (activeadmin specs call concepts).
    project = gp.load_project(project_root)
    engine = MappingEngine(extractor=FeatureExtractor(nlp=None),
                           threshold=0.5, representation="tfidf")
    matrix = engine.map_project(project)
    assert any(l.matched_function == "(concept)" and not l.orphaned for l in matrix.links)


def test_unrelated_step_is_orphaned(det_engine):
    m = det_engine.map_steps(_items("quarterly financial audit paperwork"), IMPLS)
    assert m.links[0].orphaned is True
    assert m.links[0].confidence == 0.0


def test_unmapped_impls_reported(det_engine):
    m = det_engine.map_steps(
        _items("Add <a> and <b> to get <result>",
               "Login as name <name> and <password>"),
        IMPLS)
    unmapped = {im.function for im in m.unmapped_impls}
    assert "multiply" in unmapped          # no spec step uses it
    assert "add" not in unmapped


def test_confidence_positive_for_clear_match(det_engine):
    m = det_engine.map_steps(_items("Login as name <name> and <password>"), IMPLS)
    link = m.links[0]
    assert not link.orphaned
    assert link.confidence > 0.0


def test_threshold_gate(det_engine):
    items = _items("Add <a> and <b> to get <result>")
    # Impossible threshold -> even an exact match is orphaned.
    det_engine.threshold = 1.1
    assert det_engine.map_steps(items, IMPLS).links[0].orphaned is True
    # Negative threshold -> nothing is orphaned.
    det_engine.threshold = -1.0
    assert det_engine.map_steps(items, IMPLS).links[0].orphaned is False


def test_no_impls_all_orphaned(det_engine):
    m = det_engine.map_steps(_items("Add things", "Login please"), [])
    assert m.total_steps == 2
    assert m.orphan_count == 2
    assert m.coverage == 0.0


def test_trace_row_schema(det_engine):
    m = det_engine.map_steps(_items("Add <a> and <b> to get <result>"), IMPLS)
    row = m.links[0].to_row()
    for key in ("spec_file", "step_text", "mapped_implementation",
                "similarity", "confidence", "status"):
        assert key in row
    assert row["status"] in ("MAPPED", "ORPHANED")


def test_mapped_trace_row_includes_implementation_path_and_line(det_engine):
    implementation = gp.StepImpl(
        "Add <a> and <b> to get <result>", "add", ["a", "b", "result"],
        "calc.py", line_no=12, source_path="step_impl/calc.py")
    row = det_engine.map_steps(
        _items("Add <a> and <b> to get <result>"), [implementation]
    ).links[0].to_row()

    assert row["status"] == "MAPPED"
    assert row["impl_path"] == "step_impl/calc.py"
    assert row["impl_line"] == 12


def test_orphan_trace_row_does_not_offer_implementation_target(det_engine):
    row = det_engine.map_steps(
        _items("quarterly financial audit paperwork"), IMPLS
    ).links[0].to_row()

    assert row["status"] == "ORPHANED"
    assert row["impl_path"] == ""
    assert row["impl_line"] == 0


def test_matrix_counts_consistent(det_engine):
    m = det_engine.map_steps(
        _items("Add <a> and <b> to get <result>", "totally unrelated words here"),
        IMPLS)
    assert m.total_steps == m.mapped_count + m.orphan_count


# ---------------- real project integration (md embeddings) ----------------
@pytest.fixture(scope="module")
def md_available():
    fe = FeatureExtractor()
    if not fe.has_vectors:
        pytest.skip("en_core_web_md not available")
    return True


def test_real_project_self_contained_examples_map(project_root, md_available):
    matrix = map_project_dir(project_root, threshold=0.5, representation="combined")
    assert isinstance(matrix, TraceabilityMatrix)
    assert matrix.total_steps > 0
    # The self-contained calculator/vowel spec steps map exactly to their @step.
    mapped = {(l.step_text, l.matched_function) for l in matrix.links if not l.orphaned}
    funcs_for_add = [f for (t, f) in mapped if t.startswith("Add ")]
    funcs_for_word = [f for (t, f) in mapped if t.startswith("The word")]
    assert "add" in funcs_for_add
    assert "word_has_vowels" in funcs_for_word


def test_real_project_reports_unmapped_impls(project_root, md_available):
    # Several @step impls (pure UI no-ops, the unused multiply) have no spec
    # step that maps to them, so the matrix must surface unmapped impls.
    # (We don't assert a SPECIFIC function here: with the fuzzy embedding-based
    # `combined` representation a noisy activeadmin step can spuriously claim one
    # impl at just above threshold with low confidence — the deterministic
    # tfidf test pins the exact multiply-unmapped behavior instead.)
    matrix = map_project_dir(project_root, threshold=0.5, representation="combined")
    assert len(matrix.unmapped_impls) >= 1


def test_real_project_100pct_step_coverage_in_matrix(project_root, md_available):
    # Every spec step appears in the matrix (mapped or orphaned) — traceability
    # is complete even when a step has no good match.
    project = gp.load_project(project_root)
    matrix = map_project_dir(project_root)
    assert matrix.total_steps == len(project.all_spec_steps)
