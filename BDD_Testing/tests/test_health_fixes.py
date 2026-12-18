"""Regression tests for the 2026-11 project health audit."""

import os

import gauge_parser as gp
import smell_analysis as sa
from feature_extractor import FeatureExtractor
from mapping_engine import MappingEngine
from nlp_preprocessor import NLPPreprocessor


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ---- nlp=None really means "no spaCy" ----
def test_feature_extractor_nlp_none_does_not_load_a_model():
    fe = FeatureExtractor(nlp=None)
    assert fe.nlp is None and fe.has_vectors is False


# ---- phrasal-verb particles survive preprocessing ----
def test_particles_kept_after_phrasal_verbs_fallback():
    pp = NLPPreprocessor(nlp=None)
    assert pp.preprocess("Log out").tokens == ["log", "out"]
    assert pp.preprocess("Log in with username").tokens[:2] == ["log", "in"]
    # an ordinary preposition is still a stopword
    assert "in" not in pp.preprocess("Results list contains in the page").tokens


def test_log_in_step_no_longer_maps_to_log_out():
    engine = MappingEngine(extractor=FeatureExtractor(nlp=None), representation="tfidf")
    impls = [gp.StepImpl("Log out", "(concept)", kind="concept"),
             gp.StepImpl("Log in with customer name <name> and <password>", "(concept)",
                         kind="concept")]
    items = [{"file": "a.spec", "text": "Log in with username <u> and password <p>",
              "match_text": "Log in with username <u> and password <p>", "line": 1}]
    link = engine.map_steps(items, impls).links[0]
    assert link.matched_step_text.startswith("Log in")


# ---- spec identity is the specs-relative path, concepts found project-wide ----
def test_nested_specs_get_unique_ids_and_root_concepts_load(tmp_path):
    root = str(tmp_path)
    _write(os.path.join(root, "specs", "a", "validation.spec"), "# A\n## S\n* Do a thing\n")
    _write(os.path.join(root, "specs", "b", "validation.spec"), "# B\n## S\n* Do a thing\n")
    _write(os.path.join(root, "concepts", "c.cpt"), "# Do a thing\n* sub step\n")
    project = gp.load_project(root)
    assert sorted(s.spec_id for s in project.specs) == ["a/validation.spec", "b/validation.spec"]
    assert [c.source_path for c in project.concepts] == ["concepts/c.cpt"]
    files = {l.spec_file for l in MappingEngine(extractor=FeatureExtractor(nlp=None),
                                                representation="tfidf").map_project(project).links}
    assert files == {"a/validation.spec", "b/validation.spec"}


# ---- cross-file duplicates consider every step ----
def test_clean_duplicate_steps_across_files_are_detected(tmp_path):
    # Near-copies (same meaning, slightly different wording) of otherwise
    # clean steps: no other detector flags them, which used to hide them.
    specs = os.path.join(str(tmp_path), "specs")
    _write(os.path.join(specs, "one.spec"), "# One\n## S\n* Verify order confirmation is displayed\n")
    _write(os.path.join(specs, "two.spec"), "# Two\n## S\n* Verify the order confirmation is displayed\n")
    assert not [r for f in ("one.spec", "two.spec")
                for r in sa.analyze_text(f, open(os.path.join(specs, f)).read())
                if r["line"] == 3]
    rows = sa.detect_duplicate_across_files(sa.collect_step_occurrences(specs))
    assert sorted((r["file"], r["line"]) for r in rows) == [("one.spec", 3), ("two.spec", 3)]


def test_repeated_concept_calls_are_not_reported_as_duplicates(tmp_path):
    root = str(tmp_path)
    specs = os.path.join(root, "specs")
    _write(os.path.join(root, "concepts", "c.cpt"), "# Go to the store\n* open it\n")
    _write(os.path.join(specs, "one.spec"), "# One\n## S\n* Go to the store\n")
    _write(os.path.join(specs, "two.spec"), "# Two\n## S\n* Go to the store\n")
    assert sa.detect_duplicate_across_files(sa.collect_step_occurrences(specs)) == []
