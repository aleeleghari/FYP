"""
mapping_engine.py — spec-step -> implementation mapping + Traceability Matrix (FR-004).

Uses the Sprint-3 feature vectors to align every BDD specification step with its
most similar `@step` implementation via cosine similarity (report FR-004 / UC-004):

  FR-004-01  vectorize spec steps AND @step signatures (shared TF-IDF space)
  FR-004-02  cosine similarity between every spec-step / impl pair
  FR-004-03  highest-scoring impl = the mapped counterpart
  FR-004-04  best score below `threshold` -> Orphaned Step (default 0.50,
             matching the FR-004 activity diagram)
  FR-004-05  full Traceability Matrix (step -> impl, score, confidence)

`confidence` is the decisiveness of the top match: the normalized margin between
the best and second-best implementation (a step that matches one impl clearly is
high-confidence; a step two impls fit equally well is low-confidence), and 0 for
orphans. It is deliberately distinct from the raw similarity `score`.

Also surfaces `unmapped_impls`: implementations that no spec step maps to (e.g.
the deliberately-unused `multiply` step) — the seed of the mapping-level smells
built in Sprint 6.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

import gauge_parser as gp
from feature_extractor import FeatureExtractor

DEFAULT_THRESHOLD = 0.50
# Per-representation default threshold. Cosine scales differ between feature
# spaces, so one number cannot fit all. "sbert" uses 0.40: the mean of the two
# thresholds chosen by 2-fold cross-validation in the paraphrase experiment
# (experiments/paraphrase, folds split by implementation: 0.43 and 0.38).
# For "combined" the same procedure gave 0.48/0.49, confirming the 0.50 default.
DEFAULT_THRESHOLDS = {"sbert": 0.40}
# "Weak Step Mapping" = mapped, but within this margin above the threshold
# (0.50 + 0.15 = the original 0.65 for the classic representations).
WEAK_MARGIN = 0.15

# Sentence-BERT model for the optional "sbert" representation (~90 MB, cached
# by Hugging Face after the first download). Needs `sentence-transformers`
# (requirements-experiments.txt); the tool works without it.
SBERT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
_SBERT = None


def default_threshold(representation: str) -> float:
    return DEFAULT_THRESHOLDS.get(representation, DEFAULT_THRESHOLD)


def sbert_available() -> bool:
    """True when the optional sentence-transformers package is installed."""
    import importlib.util
    return importlib.util.find_spec("sentence_transformers") is not None


def _sbert_model():
    global _SBERT
    if _SBERT is None:
        from sentence_transformers import SentenceTransformer
        _SBERT = SentenceTransformer(SBERT_MODEL)
    return _SBERT

# Gauge's step-identity rule lives in gauge_parser (shared with smell_analysis);
# used here to decide whether a concept sub-step calls a given implementation.
_STEP_ARG_RE = gp.STEP_ARG_RE
gauge_step_signature = gp.gauge_step_signature


def abstract_arguments(text: str) -> str:
    """Strip a step's ARGUMENTS, keeping the wording that identifies it.

        Log in with customer name "ScroogeMcduck" and "password"
        Log in with customer name <name>          and <password>
                        -> both become: Log in with customer name and

    A BDD step's identity is its template; the argument VALUES are data. Left in,
    they are vectorized as content words -- "ScroogeMcduck" became an
    out-of-vocabulary token while the matching concept carried <name> -- so two
    steps Gauge considers the same got different vectors, and the shorter
    unrelated "Log out the customer" won on cosine instead.

    Arguments are REMOVED rather than replaced by a placeholder token. A common
    placeholder is worse than the disease: it appears in every parameterized step,
    so it inflates similarity between unrelated ones. Substituting "<arg>" made
    'Sum of <arg> and <arg> is <arg>' score 0.81 against
    'Multiply <arg> and <arg> to get <arg>' on placeholder overlap alone, and let
    'Execute with <arg> <arg> <arg> <arg> <arg>' claim `subtract`. Removing them
    leaves the verbs and nouns -- sum / add / multiply -- to decide, which is what
    should distinguish those steps.

    Applied to both sides before vectorization only: the traceability matrix
    still reports each step's original text."""
    return " ".join(_STEP_ARG_RE.sub(" ", text or "").split())


@dataclass
class TraceLink:
    spec_file: str
    scenario: str
    step_text: str
    step_line: int
    keyword: str = ""
    segment: str = ""
    matched_function: Optional[str] = None
    matched_step_text: Optional[str] = None
    matched_file: Optional[str] = None
    matched_source_path: Optional[str] = None
    matched_line: int = 0
    score: float = 0.0          # cosine similarity to the best impl
    confidence: float = 0.0     # margin-based decisiveness of the match
    orphaned: bool = False

    def to_row(self) -> Dict[str, Any]:
        return {
            "spec_file": self.spec_file,
            "scenario": self.scenario,
            "step_line": self.step_line,
            "step_text": self.step_text,
            "keyword": self.keyword,
            "segment": self.segment,
            "mapped_implementation": "" if self.orphaned else (self.matched_step_text or ""),
            "impl_function": "" if self.orphaned else (self.matched_function or ""),
            "impl_file": "" if self.orphaned else (self.matched_file or ""),
            "impl_path": "" if self.orphaned else (self.matched_source_path or ""),
            "impl_line": 0 if self.orphaned else self.matched_line,
            "similarity": round(self.score, 4),
            "confidence": round(self.confidence, 4),
            "status": "ORPHANED" if self.orphaned else "MAPPED",
        }


@dataclass
class TraceabilityMatrix:
    links: List[TraceLink] = field(default_factory=list)
    unmapped_impls: List[gp.StepImpl] = field(default_factory=list)
    threshold: float = DEFAULT_THRESHOLD

    @property
    def total_steps(self) -> int:
        return len(self.links)

    @property
    def mapped_count(self) -> int:
        return sum(1 for l in self.links if not l.orphaned)

    @property
    def orphan_count(self) -> int:
        return sum(1 for l in self.links if l.orphaned)

    @property
    def coverage(self) -> float:
        """Fraction of steps that received a mapping (>= threshold)."""
        return self.mapped_count / self.total_steps if self.total_steps else 0.0

    def to_rows(self) -> List[Dict[str, Any]]:
        return [l.to_row() for l in self.links]


class MappingEngine:
    def __init__(self, extractor: Optional[FeatureExtractor] = None,
                 threshold: Optional[float] = None,
                 representation: str = "combined"):
        # "combined" | "embedding" | "tfidf" | "sbert"
        self.representation = representation
        if representation == "sbert":
            if not sbert_available():
                raise RuntimeError("The 'sbert' representation needs the optional "
                                   "sentence-transformers package: "
                                   "pip install -r requirements-experiments.txt")
            self.extractor = extractor   # unused: Sentence-BERT embeds whole steps
        else:
            self.extractor = extractor or FeatureExtractor()
        self.threshold = default_threshold(representation) if threshold is None else threshold

    # ---- vector selection ----
    def _vector(self, feats) -> np.ndarray:
        if self.representation == "embedding":
            return feats.embedding.astype("float32")
        if self.representation == "tfidf":
            return (feats.tfidf if feats.tfidf is not None
                    else np.zeros(1, dtype="float32")).astype("float32")
        return feats.combined_vector()

    def _embed_groups(self, groups: List[List[str]]) -> List[Optional[np.ndarray]]:
        """Vectorise several text groups in ONE shared space. The classic
        representations fit TF-IDF over every group together first (so all
        steps share a vocabulary); Sentence-BERT embeds each step whole."""
        if self.representation == "sbert":
            model = _sbert_model()
            return [np.asarray(model.encode(g, normalize_embeddings=True)) if g else None
                    for g in groups]
        self.extractor.fit([t for g in groups for t in g])
        return [np.vstack([self._vector(self.extractor.extract(t)) for t in g]) if g else None
                for g in groups]

    # ---- core mapping ----
    def map_steps(self, spec_items: List[Dict[str, Any]],
                  impls: List[gp.StepImpl],
                  usage_texts: Optional[List[str]] = None,
                  usage_owners: Optional[List[int]] = None) -> TraceabilityMatrix:
        """spec_items: list of {file, scenario, text, match_text, line, keyword}.
        impls: parsed @step implementations.
        usage_texts: extra step texts that COUNT AS USING an implementation but
        do not become traceability links -- concept sub-steps. A Gauge concept
        invokes @step implementations on the spec's behalf (spec -> concept ->
        @step), so without this an implementation reached only through a concept
        is wrongly reported as dead 'Unmapped Step Implementation' code."""
        matrix = TraceabilityMatrix(threshold=self.threshold)
        if not impls:
            for it in spec_items:
                matrix.links.append(TraceLink(
                    spec_file=it["file"], scenario=it.get("scenario", ""),
                    step_text=it["text"], step_line=it.get("line", 0),
                    keyword=it.get("keyword", ""), segment=it.get("segment", ""),
                    orphaned=True))
            return matrix

        # Shared TF-IDF space over spec match-texts + impl step-texts (+ any
        # concept sub-step usage texts, so they live in the same vector space).
        # Arguments are abstracted to a placeholder on BOTH sides first, so a
        # step is compared by its template rather than by its argument values.
        impl_texts = [im.step_text for im in impls]
        impl_match = [abstract_arguments(t) for t in impl_texts]
        spec_match = [abstract_arguments(it["match_text"]) for it in spec_items]
        usage_match = [abstract_arguments(t) for t in (usage_texts or [])]
        impl_vecs, spec_vecs, usage_vecs = self._embed_groups([impl_match, spec_match, usage_match])
        impl_norms = np.linalg.norm(impl_vecs, axis=1)

        mapped_impl_idx: set = set()

        for k, it in enumerate(spec_items):
            sims = self._cosine_to_all(spec_vecs[k], impl_vecs, impl_norms)
            order = np.argsort(sims)[::-1]
            best_i = int(order[0])
            # Preprocessing can make two implementations indistinguishable ("with
            # the example specs" / "without example spec"). Among such ties take
            # the one whose step text Gauge itself would match.
            tied = np.flatnonzero(sims >= sims[best_i] - 1e-6)
            if len(tied) > 1:
                wanted = {gauge_step_signature(it["text"]), gauge_step_signature(it["text"], True)}
                best_i = next((int(i) for i in tied
                               if gauge_step_signature(impls[i].step_text) in wanted), best_i)
            best = float(sims[best_i])
            second = float(sims[int(order[1])]) if len(order) > 1 else 0.0
            orphaned = best < self.threshold
            confidence = 0.0 if orphaned else (
                1.0 if second <= 0 else max(0.0, (best - second) / best))
            if not orphaned:
                mapped_impl_idx.add(best_i)
            im = impls[best_i]
            matrix.links.append(TraceLink(
                spec_file=it["file"], scenario=it.get("scenario", ""),
                step_text=it["text"], step_line=it.get("line", 0),
                keyword=it.get("keyword", ""), segment=it.get("segment", ""),
                matched_function=im.function, matched_step_text=im.step_text,
                matched_file=im.file, matched_source_path=im.source_path,
                matched_line=im.line_no, score=best, confidence=confidence,
                orphaned=orphaned))

        # Concept sub-steps count as usage, without creating traceability links.
        if usage_texts:
            by_signature: Dict[str, List[int]] = {}
            for i, im in enumerate(impls):
                by_signature.setdefault(gauge_step_signature(im.step_text), []).append(i)
            for u, text in enumerate(usage_texts):
                if not text or not text.strip():
                    continue
                # Gauge's own step-identity rule first: it is exact, and it is
                # how Gauge itself decides which implementation a step invokes.
                # Leaving this to the vector space misfires -- preprocessing
                # drops "in"/"out" as stopwords, so "Give an option to Log In"
                # and "... Log Out" become indistinguishable, and differing
                # parameter NAMES (<customer> vs <name>) look like different
                # steps when Gauge considers them the same.
                exact = [i for i in by_signature.get(gauge_step_signature(text), [])
                         if not usage_owners or i != usage_owners[u]]
                if exact:
                    mapped_impl_idx.update(exact)
                    continue
                sims = self._cosine_to_all(usage_vecs[u], impl_vecs, impl_norms)
                if usage_owners:
                    sims[usage_owners[u]] = -1.0    # a concept is not used by its own sub-steps
                best = float(np.max(sims))
                if best >= self.threshold:
                    # Credit every target tied at the best score, for the same
                    # reason: ties here mean "indistinguishable after
                    # preprocessing", not "the first one is the real caller".
                    for i in np.flatnonzero(sims >= best - 1e-9):
                        mapped_impl_idx.add(int(i))

        matrix.unmapped_impls = [im for i, im in enumerate(impls) if i not in mapped_impl_idx]
        return matrix

    @staticmethod
    def _cosine_to_all(v: np.ndarray, mat: np.ndarray, mat_norms: np.ndarray) -> np.ndarray:
        vn = np.linalg.norm(v)
        if vn == 0:
            return np.zeros(mat.shape[0], dtype="float32")
        denom = mat_norms * vn
        denom[denom == 0] = 1e-9
        return (mat @ v) / denom

    # ---- project convenience ----
    def map_project(self, project: gp.GaugeProject) -> TraceabilityMatrix:
        spec_items = []
        for spec, scen, step in project.all_spec_steps:
            spec_items.append({
                # specs-root-relative path, not the basename: basenames collide
                # in nested projects, and the dashboard opens a spec by this id.
                "file": spec.spec_id,
                "scenario": scen.title if scen else "(context)",
                "text": step.text,
                "match_text": step.text_without_keyword or step.text,
                "line": step.line_no,
                "keyword": step.keyword,
                "segment": step.segment,
            })
        # Concepts are legitimate spec->implementation targets in Gauge: a step
        # that calls a concept is "implemented by" that concept. Including them
        # lets concept-call steps map instead of falsely appearing orphaned.
        targets = list(project.impls) + gp.concepts_as_impls(project.concepts)
        # A concept's sub-steps invoke implementations (and other concepts) on the
        # spec's behalf, so they mark those targets as used for the
        # dead-code check without appearing as traceability links themselves.
        usage_texts = [s for c in project.concepts for s in c.sub_steps]
        usage_owners = [len(project.impls) + i for i, c in enumerate(project.concepts) for _ in c.sub_steps]
        return self.map_steps(spec_items, targets, usage_texts=usage_texts, usage_owners=usage_owners)


def map_project_dir(root: str, threshold: Optional[float] = None,
                    representation: str = "combined",
                    specs_subdir: str = "specs") -> TraceabilityMatrix:
    project = gp.load_project(root, specs_subdir=specs_subdir)
    engine = MappingEngine(threshold=threshold, representation=representation)
    return engine.map_project(project)


if __name__ == "__main__":
    import sys
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    matrix = map_project_dir(root)
    print(f"Steps: {matrix.total_steps} | mapped: {matrix.mapped_count} | "
          f"orphaned: {matrix.orphan_count} | coverage: {matrix.coverage:.0%}")
    print(f"Unmapped implementations: {[im.function for im in matrix.unmapped_impls]}\n")
    for l in matrix.links:
        tag = "ORPHAN" if l.orphaned else f"-> {l.matched_function} ({l.score:.2f}, conf {l.confidence:.2f})"
        print(f"  [{l.spec_file}] {l.step_text[:55]:55s} {tag}")
