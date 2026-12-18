"""Sprint 3 tests — feature_extractor.py (FR-003)."""

import numpy as np
import pytest

from feature_extractor import FeatureExtractor, StepFeatures, POS_TAGS

CORPUS = [
    "Login as name <name> and <password>",
    "Log in with customer name and password",
    "Add <a> and <b> to get <result>",
    "The word <word> has <count> vowels",
    "Given the user is logged in",
]


def _cos(a, b):
    a = a / (np.linalg.norm(a) or 1)
    b = b / (np.linalg.norm(b) or 1)
    return float(np.dot(a, b))


# ---------------- deterministic path (no model needed) ----------------
@pytest.fixture
def det_fe():
    fe = FeatureExtractor(nlp=None)
    fe.fit(CORPUS)
    return fe


def test_tfidf_fitted_and_transformed(det_fe):
    f = det_fe.extract("Login as name <name> and <password>")
    assert det_fe.is_fitted
    assert f.tfidf is not None
    assert f.tfidf.shape[0] > 0


def test_combined_vector_dims_consistent(det_fe):
    dims = {det_fe.extract(t).combined_vector().shape[0] for t in CORPUS}
    assert len(dims) == 1, f"combined vectors must share one dimensionality, got {dims}"


def test_param_count(det_fe):
    assert det_fe.extract("Login as name <name> and <password>").param_count == 2
    assert det_fe.extract("Checkout now").param_count == 0


def test_keyword_detection(det_fe):
    assert det_fe.extract("Given the user is logged in").keyword == "given"
    assert det_fe.extract("Add two numbers").keyword == ""


def test_action_verb_fallback(det_fe):
    assert det_fe.extract("Add <a> and <b> to get <result>").action_verb == "add"


def test_ngrams_present(det_fe):
    f = det_fe.extract("Login as name and password")
    assert any(" " in g for g in f.ngrams)  # bigrams/trigrams are space-joined


def test_empty_step_is_zero_vectors(det_fe):
    f = det_fe.extract("!!! ???")
    assert not f.tokens
    assert not np.any(f.embedding)          # zero embedding
    # combined vector still has the fixed dimensionality
    assert f.combined_vector().shape[0] == det_fe.extract(CORPUS[0]).combined_vector().shape[0]


def test_fit_extract_helper(det_fe):
    fe = FeatureExtractor(nlp=None)
    feats = fe.fit_extract(CORPUS)
    assert len(feats) == len(CORPUS)
    assert all(isinstance(f, StepFeatures) for f in feats)


# ---------------- md model path (embeddings / linguistic) ----------------
@pytest.fixture(scope="module")
def md_fe():
    fe = FeatureExtractor()  # loads en_core_web_md by default
    if not fe.has_vectors:
        pytest.skip("en_core_web_md not available")
    fe.fit(CORPUS)
    return fe


def test_embedding_dim_and_nonzero(md_fe):
    f = md_fe.extract("Log in with customer name and password")
    assert f.embedding.shape[0] == 300
    assert np.any(f.embedding)


def test_semantic_similarity_ranks_paraphrase_higher(md_fe):
    login_spec = md_fe.extract("Login as name and password").embedding
    login_impl = md_fe.extract("Log in with customer name and password").embedding
    calc = md_fe.extract("Add two numbers to get a result").embedding
    assert _cos(login_spec, login_impl) > _cos(login_spec, calc)


def test_pos_and_dependencies(md_fe):
    f = md_fe.extract("The customer adds a book to the cart")
    assert f.pos_counts.get("VERB", 0) >= 1
    assert f.pos_counts.get("NOUN", 0) >= 1
    assert f.pos_ratios.shape[0] == len(POS_TAGS)
    assert f.dependencies  # (token, dep, head) triples
    assert f.dep_depth >= 1


def test_action_verb_via_spacy(md_fe):
    assert md_fe.extract("Add <a> and <b> to get <result>").action_verb == "add"


def test_param_placeholder_is_oov(md_fe):
    f = md_fe.extract("Login as name <name> and <password>")
    assert "<name>" in f.oov_tokens or "<password>" in f.oov_tokens
