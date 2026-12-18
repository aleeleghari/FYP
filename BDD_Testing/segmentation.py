"""
segmentation.py — Specification Segmentation Module (FR-007).

Labels every BDD step with a semantic category so smells and traceability can be
grouped by intent:

    User Action  |  System Action  |  System Response  |  Not Identified

Decision order (report FR-007-01..03 + the worked shopping.spec example):

  1. Custom keyword override from config (FR-007-06).
  2. Assertion / verification wording -> System Response
     (verify/check/displayed/shown/returns/...).
  3. Hedge / vague wording -> Not Identified
     (maybe/perhaps/some/depending/...); assertions above take precedence, so
     "check ... approximately 25 products" stays a System Response.
  4. Dependency-parsed subject agent (FR-007-02): human agent (user/customer/...)
     -> User Action; system agent (system/page/api/...) -> System Action.
  5. Imperative action verb (open/click/enter/add/...) -> User Action.
  6. BDD keyword fallback: when -> User Action; given/assume/precondition ->
     System Action; then -> System Response.
  7. Otherwise -> Not Identified (FR-007-03).

Uses spaCy dependency parsing when available (subject detection); degrades to a
keyword/word-list heuristic otherwise. Custom agent/verb lists and keyword
overrides are loadable from a YAML (or JSON) config (FR-007-06).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

USER_ACTION = "User Action"
SYSTEM_ACTION = "System Action"
SYSTEM_RESPONSE = "System Response"
NOT_IDENTIFIED = "Not Identified"
SEGMENTS = [USER_ACTION, SYSTEM_ACTION, SYSTEM_RESPONSE, NOT_IDENTIFIED]

_HUMAN_AGENTS = {
    "user", "customer", "admin", "administrator", "member", "visitor", "guest",
    "client", "person", "buyer", "shopper", "tester", "i", "we", "they", "he",
    "she", "someone", "operator", "analyst",
}
_SYSTEM_AGENTS = {
    "system", "application", "app", "page", "server", "service", "api", "browser",
    "site", "website", "platform", "pipeline", "dashboard", "tool", "database",
    "engine", "screen", "ui", "backend", "cluster", "subsystem",
}
_ACTION_VERBS = {
    "open", "click", "enter", "type", "select", "choose", "navigate", "go",
    "login", "log", "sign", "submit", "add", "remove", "delete", "update",
    "provide", "place", "checkout", "search", "upload", "download", "press",
    "tap", "set", "fill", "visit", "browse", "sort", "filter", "reserve",
    "return", "renew", "buy", "purchase", "call", "run", "simulate", "export",
}
_ASSERTION_WORDS = {
    "verify", "check", "ensure", "confirm", "assert", "expect", "validate",
    "should", "must", "displayed", "shown", "appears", "returns", "contains",
    "expected", "verified",
}
_HEDGE_WORDS = {
    "maybe", "perhaps", "possibly", "probably", "might", "some", "depending",
    "sometimes", "usually", "typically", "generally", "sort", "roughly",
}


@dataclass
class SegmentConfig:
    human_agents: Set[str] = field(default_factory=lambda: set(_HUMAN_AGENTS))
    system_agents: Set[str] = field(default_factory=lambda: set(_SYSTEM_AGENTS))
    action_verbs: Set[str] = field(default_factory=lambda: set(_ACTION_VERBS))
    assertion_words: Set[str] = field(default_factory=lambda: set(_ASSERTION_WORDS))
    hedge_words: Set[str] = field(default_factory=lambda: set(_HEDGE_WORDS))
    # keyword (lowercase) -> forced segment label
    keyword_overrides: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def default(cls) -> "SegmentConfig":
        return cls()

    @classmethod
    def from_dict(cls, data: Dict) -> "SegmentConfig":
        cfg = cls.default()
        for name in ("human_agents", "system_agents", "action_verbs",
                     "assertion_words", "hedge_words"):
            vals = data.get(name)
            if vals:
                target = getattr(cfg, name)
                if data.get(f"replace_{name}"):
                    target.clear()
                target.update(w.lower() for w in vals)
        overrides = data.get("keyword_overrides") or {}
        cfg.keyword_overrides = {k.lower(): v for k, v in overrides.items()}
        return cfg

    @classmethod
    def from_file(cls, path: str) -> "SegmentConfig":
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        if path.lower().endswith((".yaml", ".yml")):
            import yaml
            data = yaml.safe_load(text) or {}
        else:
            data = json.loads(text) if text.strip() else {}
        return cls.from_dict(data)


class Segmenter:
    def __init__(self, nlp: object = None, config: Optional[SegmentConfig] = None,
                 load_model: bool = False, model: str = "en_core_web_sm"):
        self.config = config or SegmentConfig.default()
        if nlp is not None:
            self.nlp = nlp
        elif load_model:
            self.nlp = self._load(model)
        else:
            self.nlp = None

    @staticmethod
    def _load(model: str):
        try:
            import spacy
            try:
                return spacy.load(model)
            except OSError:
                return None
        except ImportError:
            return None

    # ---- helpers ----
    def _words(self, text: str) -> List[str]:
        return [w for w in _tokenize(text)]

    def _agent_from_doc(self, doc) -> Optional[str]:
        for tok in doc:
            if tok.dep_ in ("nsubj", "nsubjpass", "expl"):
                lemma = tok.lemma_.lower()
                low = tok.lower_
                if lemma in self.config.human_agents or low in self.config.human_agents:
                    return "human"
                if lemma in self.config.system_agents or low in self.config.system_agents:
                    return "system"
        # named-entity person as a fallback human signal
        for ent in getattr(doc, "ents", []):
            if ent.label_ == "PERSON":
                return "human"
        return None

    def _agent_from_words(self, words: List[str]) -> Optional[str]:
        for w in words:
            if w in self.config.human_agents:
                return "human"
        for w in words:
            if w in self.config.system_agents:
                return "system"
        return None

    # ---- public ----
    def segment(self, text: str, keyword: str = "") -> str:
        if not text or not text.strip():
            return NOT_IDENTIFIED
        words = self._words(text)
        wordset = set(words)
        keyword = (keyword or "").lower()

        # 1. explicit override
        if keyword and keyword in self.config.keyword_overrides:
            return self.config.keyword_overrides[keyword]

        # 2. assertion / verification -> System Response
        if wordset & self.config.assertion_words:
            return SYSTEM_RESPONSE

        # 3. hedge / vague -> Not Identified
        if wordset & self.config.hedge_words:
            return NOT_IDENTIFIED

        # 4. dependency-parsed subject agent
        agent = None
        if self.nlp is not None:
            agent = self._agent_from_doc(self.nlp(text))
        if agent is None:
            agent = self._agent_from_words(words)
        if agent == "human":
            return USER_ACTION
        if agent == "system":
            return SYSTEM_ACTION

        # 5. imperative action verb
        if wordset & self.config.action_verbs:
            return USER_ACTION

        # 6. BDD keyword fallback
        if keyword == "when":
            return USER_ACTION
        if keyword in ("given", "assume", "precondition"):
            return SYSTEM_ACTION
        if keyword == "then":
            return SYSTEM_RESPONSE

        # 7. give up
        return NOT_IDENTIFIED

    def segment_step(self, step) -> str:
        label = self.segment(step.text, keyword=getattr(step, "keyword", ""))
        try:
            step.segment = label
        except Exception:
            pass
        return label

    def segment_project(self, project) -> Dict[str, int]:
        """Label every step in the project (in place). Returns per-segment counts."""
        counts = {s: 0 for s in SEGMENTS}
        for spec in project.specs:
            for step in spec.all_steps:
                counts[self.segment_step(step)] += 1
        return counts


_WORD_RE = None


def _tokenize(text: str) -> List[str]:
    import re
    global _WORD_RE
    if _WORD_RE is None:
        _WORD_RE = re.compile(r"[a-zA-Z]+")
    return [w.lower() for w in _WORD_RE.findall(text)]


if __name__ == "__main__":
    seg = Segmenter(load_model=True)
    examples = [
        ('Open the homepage and click the search textbox', ''),
        ('then enter product name and click the search button', ''),
        ('Check that search results are displayed and verify products', ''),
        ('Maybe click on some filters and perhaps sort by price', ''),
        ('Add <a> and <b> to get <result>', ''),
        ('Given the user has items in cart', 'given'),
        ('The system should process the payment', ''),
    ]
    for text, kw in examples:
        print(f"{seg.segment(text, kw):16s} <- {text!r}")
