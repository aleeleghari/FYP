"""
nlp_preprocessor.py — NLP preprocessing pipeline (FR-002).

Transforms a raw BDD step text into a normalized token list ready for feature
extraction and mapping. Pipeline (report FR-002-01..05 / UC-002):

  1. Lowercase.
  2. Remove non-alphanumeric characters, EXCEPT BDD parameter delimiters
     `< >` (UC-002 step 3) so `<name>` survives as a unit.
  3. Tokenize with spaCy.
  4. Remove stopwords, but preserve BDD keywords via a whitelist
     (given, when, then, and, but).
  5. Lemmatize with spaCy's `.lemma_`.

`<param>` placeholders are kept verbatim (they are meaningful on both the spec
and the implementation side of the mapping, so they must survive symmetrically).

Degrades gracefully: if spaCy or its model isn't available, falls back to a
regex tokenizer + a small built-in stopword set with no lemmatization, so the
pipeline still runs (just with slightly lower quality). Pass an explicit
`nlp=None` to force the fallback (used by the tests to exercise both paths).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional, Set

# BDD keywords preserved even though they are ordinary English stopwords.
BDD_KEYWORD_WHITELIST: Set[str] = {"given", "when", "then", "and", "but"}

# Phrasal-verb particles. They are ordinary stopwords, but after a verb they
# carry the meaning: "Log in" vs "Log out", "Sign up" vs "Sign off". Dropped,
# both collapse to "log", so "Log in with username <u> and password <p>" mapped
# to the concept "Log out" (whose whole vector was just "log").
PHRASAL_PARTICLES: Set[str] = {"in", "out", "up", "down", "on", "off"}
# Verbs that commonly take a particle in test steps; used when the POS tagger
# is unavailable (fallback path) or mis-tags the verb ("Log" -> NOUN/PROPN).
PHRASAL_HEADS: Set[str] = {
    "log", "sign", "check", "opt", "set", "back", "pick", "drop", "fill", "look",
    "turn", "switch", "shut", "start", "clean", "clear", "zoom", "scroll", "close",
    "open", "roll", "top", "power", "boot", "load", "spin", "tear", "wind",
}

# Keep letters, digits, underscore, whitespace, and the < > parameter delimiters.
_CLEAN_RE = re.compile(r"[^a-z0-9_<>\s]+")
_WS_RE = re.compile(r"\s+")
_PARAM_RE = re.compile(r"<\w+>")
_WORD_RE = re.compile(r"[a-z0-9_]+")

# Minimal stopword set for the no-spaCy fallback path (kept small on purpose;
# the real path uses spaCy's full list).
_FALLBACK_STOPWORDS: Set[str] = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "to", "of",
    "in", "on", "at", "for", "with", "as", "by", "it", "its", "this", "that",
    "these", "those", "from", "into", "up", "out", "so", "if", "or", "not",
    "should", "will", "shall",
}

_SENTINEL = "0"  # class-level default cache key


@dataclass
class PreprocessResult:
    original: str
    tokens: List[str] = field(default_factory=list)   # normalized, lemmatized tokens
    cleaned_text: str = ""                             # text after clean() (pre-tokenization)

    @property
    def normalized_text(self) -> str:
        return " ".join(self.tokens)

    @property
    def is_empty(self) -> bool:
        return len(self.tokens) == 0


def clean_text(text: str) -> str:
    """FR-002-01/02: lowercase + strip non-alphanumerics (keep `< >` and `_`)."""
    if not text:
        return ""
    lowered = text.lower()
    stripped = _CLEAN_RE.sub(" ", lowered)
    return _WS_RE.sub(" ", stripped).strip()


class NLPPreprocessor:
    def __init__(self, model: str = "en_core_web_sm",
                 keyword_whitelist: Optional[Set[str]] = None,
                 extra_stopwords: Optional[Set[str]] = None,
                 nlp: object = _SENTINEL):
        self.whitelist = {w.lower() for w in (keyword_whitelist or BDD_KEYWORD_WHITELIST)}
        self.extra_stopwords = {w.lower() for w in (extra_stopwords or set())}

        if nlp is _SENTINEL:
            self.nlp = self._load_model(model)
        else:
            self.nlp = nlp  # explicit injection (including None to force fallback)

        if self.nlp is not None:
            try:
                self.stopwords = set(self.nlp.Defaults.stop_words)
            except Exception:
                self.stopwords = set(_FALLBACK_STOPWORDS)
        else:
            self.stopwords = set(_FALLBACK_STOPWORDS)
        self.stopwords |= self.extra_stopwords

    @staticmethod
    def _load_model(model: str):
        try:
            import spacy
            try:
                return spacy.load(model, disable=["ner", "parser"])
            except OSError:
                print(f'[WARN] spaCy model "{model}" not found; using regex fallback preprocessing.')
                return None
        except ImportError:
            print("[WARN] spaCy not installed; using regex fallback preprocessing.")
            return None

    # ---- token-level helpers ----
    def _keep_token(self, lemma: str, lower: str) -> bool:
        if not lemma:
            return False
        if lower in self.whitelist:
            return True
        if lower in self.stopwords or lemma in self.stopwords:
            return False
        return True

    def _tokens_spacy(self, text: str) -> List[str]:
        out: List[str] = []
        prev = None
        for tok in self.nlp(text):
            if tok.is_space or tok.is_punct:
                continue
            lower = tok.lower_
            # Whitelisted BDD keywords keep their surface form (not the lemma:
            # spaCy lemmatizes "given" -> "give", which loses the keyword).
            if lower in self.whitelist:
                out.append(lower)
            elif lower in PHRASAL_PARTICLES and prev is not None and (
                    tok.tag_ == "RP"    # tagger says particle ("log out")
                    or prev.lemma_.lower() in PHRASAL_HEADS
                    or prev.lower_ in PHRASAL_HEADS):
                # Particle of a phrasal verb: keep it. A preposition after an
                # ordinary verb ("contains in the page") is still dropped.
                out.append(lower)
            else:
                lemma = tok.lemma_.lower().strip()
                if self._keep_token(lemma, lower):
                    out.append(lemma)
            prev = tok
        return out

    def _tokens_fallback(self, text: str) -> List[str]:
        out: List[str] = []
        prev = ""
        for w in _WORD_RE.findall(text):
            if w in self.whitelist:
                out.append(w)
            elif w in PHRASAL_PARTICLES and prev in PHRASAL_HEADS:
                out.append(w)
            elif w not in self.stopwords:
                out.append(w)
            prev = w
        return out

    def _process_segment(self, text: str) -> List[str]:
        text = text.strip()
        if not text:
            return []
        if self.nlp is not None:
            return self._tokens_spacy(text)
        return self._tokens_fallback(text)

    # ---- public API ----
    def preprocess(self, text: str) -> PreprocessResult:
        cleaned = clean_text(text)
        result = PreprocessResult(original=text, cleaned_text=cleaned)
        if not cleaned:
            return result

        # Preserve `<param>` placeholders verbatim by processing the spans
        # around them separately and re-inserting the placeholder as one token.
        tokens: List[str] = []
        pos = 0
        for m in _PARAM_RE.finditer(cleaned):
            tokens.extend(self._process_segment(cleaned[pos:m.start()]))
            tokens.append(m.group(0))  # keep "<name>"
            pos = m.end()
        tokens.extend(self._process_segment(cleaned[pos:]))

        result.tokens = tokens
        return result

    def preprocess_many(self, texts: List[str]) -> List[PreprocessResult]:
        return [self.preprocess(t) for t in texts]


# Convenience module-level singleton (lazily created) for simple callers.
_default: Optional[NLPPreprocessor] = None


def get_default_preprocessor() -> NLPPreprocessor:
    global _default
    if _default is None:
        _default = NLPPreprocessor()
    return _default


def preprocess(text: str) -> PreprocessResult:
    return get_default_preprocessor().preprocess(text)


if __name__ == "__main__":
    pp = NLPPreprocessor()
    samples = [
        'Log in with customer name "Scrooge" and "password"',
        "Login as name <name> and <password>",
        "Given the user has items in cart",
        "The word <word> has <count> vowels",
    ]
    for s in samples:
        r = pp.preprocess(s)
        print(f"{s!r}\n   -> {r.tokens}")
