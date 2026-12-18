"""
feature_extractor.py — multi-dimensional feature extraction (FR-003).

Turns each preprocessed BDD step (and each @step implementation signature) into
a combined feature vector that the mapping engine (Sprint 4) compares. Feature
families (report FR-003-01..07):

  Linguistic:
    - POS tag distribution (VERB/NOUN/ADJ/... ratios)         FR-003-01
    - Named entities                                          FR-003-02
    - Dependency parse (relations + tree depth)               FR-003-03
  Contextual:
    - TF-IDF over the corpus (fit once, transform per step)   FR-003-04
    - bigram / trigram n-grams                                FR-003-05
    - 300-dim word embedding (mean of token vectors, md)      FR-003-06
  Domain-specific:                                            FR-003-07
    - BDD keyword type, action verb, parameter count, complexity score

Out-of-vocabulary tokens (e.g. `<param>` placeholders, framework verbs missing
from GloVe) fall back to a zero vector and are logged (UC-003 alternate flow).

The embedding requires vectors, so `en_core_web_md` is used (en_core_web_sm has
no real word vectors). If md is unavailable it still runs, but embeddings are
zero vectors (flagged via `.has_vectors`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from nlp_preprocessor import NLPPreprocessor

# Canonical POS tags we build a fixed-order ratio vector over.
POS_TAGS = ["VERB", "NOUN", "PROPN", "ADJ", "ADV", "ADP",
            "DET", "PRON", "NUM", "AUX", "PART", "CCONJ", "SCONJ"]
_BDD_KEYWORDS = ["given", "when", "then", "and", "but"]
_EMBED_DIM = 300

# Default for `nlp=`: "load the model". A sentinel (not None) is needed so an
# explicit `nlp=None` can mean "no spaCy at all" -- the documented fast,
# deterministic fallback. With `None` as the default, `nlp=None` silently loaded
# en_core_web_md anyway, so the dashboard's "Fast (TF-IDF)" mode paid the full
# model-load cost (~20s) and was not the deterministic path the tests assume.
_LOAD_MODEL = object()


def _l2norm(vec: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(vec)
    return vec / n if n > 0 else vec


@dataclass
class StepFeatures:
    text: str
    tokens: List[str] = field(default_factory=list)

    # contextual
    embedding: np.ndarray = field(default_factory=lambda: np.zeros(_EMBED_DIM, dtype="float32"))
    tfidf: Optional[np.ndarray] = None
    ngrams: List[str] = field(default_factory=list)
    oov_tokens: List[str] = field(default_factory=list)

    # linguistic
    pos_counts: Dict[str, int] = field(default_factory=dict)
    pos_ratios: np.ndarray = field(default_factory=lambda: np.zeros(len(POS_TAGS), dtype="float32"))
    entities: List[Tuple[str, str]] = field(default_factory=list)
    dependencies: List[Tuple[str, str, str]] = field(default_factory=list)
    dep_depth: int = 0

    # domain
    keyword: str = ""
    action_verb: str = ""
    param_count: int = 0
    complexity: float = 0.0

    def _domain_vector(self) -> np.ndarray:
        onehot = np.array([1.0 if self.keyword == k else 0.0 for k in _BDD_KEYWORDS], dtype="float32")
        scalars = np.array([
            float(self.param_count),
            self.complexity / 20.0,               # rough scale into ~0..1+
            1.0 if self.action_verb else 0.0,
        ], dtype="float32")
        return np.concatenate([onehot, scalars])

    def combined_vector(self, weights: Optional[Dict[str, float]] = None) -> np.ndarray:
        """Single concatenated feature vector (report: 'all feature types are
        concatenated into a single multi-dimensional feature vector'). Each
        block is L2-normalized first so the heterogeneous scales don't let one
        block dominate the cosine similarity."""
        w = {"embedding": 1.0, "tfidf": 1.0, "pos": 0.5, "domain": 0.5}
        if weights:
            w.update(weights)
        parts = [w["embedding"] * _l2norm(self.embedding.astype("float32"))]
        if self.tfidf is not None and self.tfidf.size:
            parts.append(w["tfidf"] * _l2norm(self.tfidf.astype("float32")))
        parts.append(w["pos"] * self.pos_ratios.astype("float32"))
        parts.append(w["domain"] * self._domain_vector())
        return np.concatenate(parts)


class FeatureExtractor:
    def __init__(self, model: str = "en_core_web_md", nlp: object = _LOAD_MODEL,
                 preprocessor: Optional[NLPPreprocessor] = None,
                 ngram_range: Tuple[int, int] = (1, 3)):
        self.nlp = self._load_model(model) if nlp is _LOAD_MODEL else nlp
        self.has_vectors = bool(self.nlp is not None
                                and getattr(self.nlp.vocab, "vectors_length", 0))
        self.embed_dim = (self.nlp.vocab.vectors_length if self.has_vectors else _EMBED_DIM)
        # Reuse the same spaCy pipeline for preprocessing (normalized tokens),
        # so we load one model, not two.
        self.pre = preprocessor or NLPPreprocessor(nlp=self.nlp)
        self.ngram_range = ngram_range
        self._vectorizer = None  # fitted TfidfVectorizer

    @staticmethod
    def _load_model(model: str):
        try:
            import spacy
            try:
                return spacy.load(model)
            except OSError:
                print(f'[WARN] spaCy model "{model}" not found; embeddings will be zero vectors.')
                return None
        except ImportError:
            print("[WARN] spaCy not installed; embeddings will be zero vectors.")
            return None

    # ---------- TF-IDF corpus fit ----------
    def fit(self, documents: List[str]) -> "FeatureExtractor":
        """Fit the TF-IDF vocabulary over the whole corpus (spec steps + impl
        signatures) so every step is transformed into the same vector space."""
        from sklearn.feature_extraction.text import TfidfVectorizer
        norm_docs = [self.pre.preprocess(d).normalized_text for d in documents]
        # Guard: TfidfVectorizer raises if the whole corpus is empty-vocabulary.
        if not any(doc.strip() for doc in norm_docs):
            self._vectorizer = None
            return self
        self._vectorizer = TfidfVectorizer(ngram_range=self.ngram_range, min_df=1)
        self._vectorizer.fit(norm_docs)
        return self

    @property
    def is_fitted(self) -> bool:
        return self._vectorizer is not None

    # ---------- per-step extraction ----------
    def _embedding_and_oov(self, tokens: List[str]) -> Tuple[np.ndarray, List[str]]:
        dim = self.embed_dim
        if not self.has_vectors or not tokens:
            return np.zeros(dim, dtype="float32"), []
        vecs, oov = [], []
        vocab = self.nlp.vocab
        for tok in tokens:
            lex = vocab[tok]
            if lex.has_vector and np.any(lex.vector):
                vecs.append(lex.vector)
            else:
                oov.append(tok)
        if not vecs:
            return np.zeros(dim, dtype="float32"), oov
        return np.mean(vecs, axis=0).astype("float32"), oov

    @staticmethod
    def _ngrams(tokens: List[str]) -> List[str]:
        out = []
        for n in (2, 3):
            for i in range(len(tokens) - n + 1):
                out.append(" ".join(tokens[i:i + n]))
        return out

    @staticmethod
    def _dep_depth(doc) -> int:
        best = 0
        for tok in doc:
            depth, cur, guard = 0, tok, 0
            while cur.head != cur and guard < 100:
                depth += 1
                cur = cur.head
                guard += 1
            best = max(best, depth)
        return best

    def extract(self, text: str, keyword: str = "") -> StepFeatures:
        pre = self.pre.preprocess(text)
        tokens = pre.tokens
        feats = StepFeatures(text=text, tokens=tokens)

        # contextual: embedding + oov
        feats.embedding, feats.oov_tokens = self._embedding_and_oov(tokens)
        feats.ngrams = self._ngrams(tokens)
        if self.is_fitted:
            feats.tfidf = self._vectorizer.transform([pre.normalized_text]).toarray()[0].astype("float32")

        # domain: keyword + params
        feats.keyword = (keyword or _detect_keyword(text)).lower()
        feats.param_count = text.count("<")

        # linguistic (needs a parsed doc)
        if self.nlp is not None:
            doc = self.nlp(text)
            counts: Dict[str, int] = {}
            first_verb = ""
            for tok in doc:
                if tok.is_space or tok.is_punct:
                    continue
                counts[tok.pos_] = counts.get(tok.pos_, 0) + 1
                if not first_verb and tok.pos_ == "VERB":
                    first_verb = tok.lemma_.lower()
                feats.dependencies.append((tok.text, tok.dep_, tok.head.text))
            feats.pos_counts = counts
            total = sum(counts.values()) or 1
            feats.pos_ratios = np.array([counts.get(t, 0) / total for t in POS_TAGS], dtype="float32")
            feats.entities = [(e.text, e.label_) for e in doc.ents]
            feats.action_verb = first_verb
            feats.dep_depth = self._dep_depth(doc)
            feats.complexity = float(len(tokens) + feats.dep_depth)
        else:
            feats.action_verb = _first_action_word(tokens)
            feats.complexity = float(len(tokens))

        return feats

    def extract_many(self, texts: List[str]) -> List[StepFeatures]:
        return [self.extract(t) for t in texts]

    def fit_extract(self, texts: List[str]) -> List[StepFeatures]:
        self.fit(texts)
        return self.extract_many(texts)


# ---------- small helpers (no-spaCy fallbacks) ----------
_ACTION_WORDS = {"click", "enter", "select", "navigate", "type", "submit", "open",
                 "add", "remove", "login", "log", "sign", "go", "verify", "check",
                 "provide", "choose", "place", "checkout"}


def _detect_keyword(text: str) -> str:
    first = text.strip().split(" ", 1)[0].lower() if text.strip() else ""
    return first if first in _BDD_KEYWORDS else ""


def _first_action_word(tokens: List[str]) -> str:
    for t in tokens:
        if t in _ACTION_WORDS:
            return t
    return ""


if __name__ == "__main__":
    fe = FeatureExtractor()
    corpus = [
        "Login as name <name> and <password>",
        "Log in with customer name and password",
        "Add <a> and <b> to get <result>",
        "The word <word> has <count> vowels",
    ]
    fe.fit(corpus)
    for t in corpus:
        f = fe.extract(t)
        print(f"{t!r}")
        print(f"   emb[{f.embedding.shape[0]}] |tfidf|={0 if f.tfidf is None else f.tfidf.shape[0]} "
              f"pos={f.pos_counts} action={f.action_verb!r} params={f.param_count} "
              f"complexity={f.complexity} combined={f.combined_vector().shape[0]}d oov={f.oov_tokens}")
