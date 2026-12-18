"""Sprint 2 tests — nlp_preprocessor.py (FR-002)."""

import pytest

import nlp_preprocessor as npp
from nlp_preprocessor import NLPPreprocessor, clean_text


@pytest.fixture
def fallback_pp():
    # nlp=None forces the deterministic regex fallback (no model dependency).
    return NLPPreprocessor(nlp=None)


@pytest.fixture(scope="module")
def spacy_pp():
    pp = NLPPreprocessor()
    if pp.nlp is None:
        pytest.skip("spaCy model en_core_web_sm not available")
    return pp


# ---------------- clean_text (FR-002-01/02) ----------------
def test_clean_lowercases_and_strips_punctuation():
    assert clean_text('Say "Hi", now!') == "say hi now"


def test_clean_preserves_param_delimiters_and_underscore():
    assert clean_text("Provide <first_name> here!") == "provide <first_name> here"


def test_clean_empty():
    assert clean_text("!!! ??? ...") == ""


# ---------------- fallback path (deterministic) ----------------
def test_fallback_removes_stopwords_keeps_content(fallback_pp):
    r = fallback_pp.preprocess('Log in with customer name "Scrooge" and "password"')
    assert "scrooge" in r.tokens
    assert "customer" in r.tokens
    assert "with" not in r.tokens        # stopword removed
    assert "and" in r.tokens             # BDD keyword whitelisted


def test_fallback_preserves_param_placeholders(fallback_pp):
    r = fallback_pp.preprocess("Login as name <name> and <password>")
    assert "<name>" in r.tokens
    assert "<password>" in r.tokens
    assert "and" in r.tokens             # whitelisted
    assert "as" not in r.tokens          # stopword removed


def test_fallback_preserves_bdd_keyword(fallback_pp):
    r = fallback_pp.preprocess("Given the user has items in cart")
    assert "given" in r.tokens           # whitelist, not dropped as stopword
    assert "the" not in r.tokens


def test_empty_after_preprocessing_is_flagged(fallback_pp):
    r = fallback_pp.preprocess("!!! ??? ...")
    assert r.is_empty
    assert r.tokens == []


def test_preprocess_many(fallback_pp):
    results = fallback_pp.preprocess_many(["Log out", "Checkout now"])
    assert len(results) == 2
    assert all(hasattr(r, "tokens") for r in results)


def test_whitelist_keyword_not_lemmatized_away(fallback_pp):
    # "then"/"but" must survive as-is even though they're common stopwords.
    r = fallback_pp.preprocess("Then verify the order but not the cart")
    assert "then" in r.tokens
    assert "but" in r.tokens


# ---------------- spaCy path (lemmatization) ----------------
def test_spacy_lemmatizes(spacy_pp):
    r = spacy_pp.preprocess("The customer adds two books to their carts")
    # plural/inflected forms reduce to their lemma
    assert "book" in r.tokens
    assert "cart" in r.tokens
    assert "books" not in r.tokens
    assert "carts" not in r.tokens


def test_spacy_preserves_params_and_keywords(spacy_pp):
    r = spacy_pp.preprocess("Login as name <name> and <password>")
    assert "<name>" in r.tokens
    assert "<password>" in r.tokens
    assert "and" in r.tokens


def test_spacy_empty(spacy_pp):
    assert spacy_pp.preprocess("   ...  ").is_empty


# ---------------- module-level convenience API ----------------
def test_module_level_preprocess_smoke():
    r = npp.preprocess("Log out the customer")
    assert not r.is_empty
    assert "customer" in r.tokens
