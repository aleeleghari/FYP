import os
import re
import csv
import codecs
import json
import hashlib
from functools import lru_cache
import pandas as pd
from datetime import datetime
from collections import defaultdict
from typing import List, Dict, Any, Optional, Tuple, Set

from severity import severity_for

# ---------------- Configuration ----------------
# Defaults resolve relative to this file rather than the working directory, so
# running the detector from another folder still finds specs/ and writes its
# outputs next to the project instead of scattering them into the CWD. app.py
# passes absolute SPECS_ROOT / RESULTS_FILE values, which still take precedence.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SPECS_ROOT = os.environ.get("SPECS_ROOT", os.path.join(BASE_DIR, "specs"))
OUTPUT_CSV = os.environ.get("SMELL_REPORT_CSV", os.path.join(BASE_DIR, "smell_report.csv"))
DASHBOARD_JSON = os.environ.get("RESULTS_FILE", os.path.join(BASE_DIR, "test_results.json"))

# Thresholds / knobs
LONG_SCENARIO_WORDS = 200
LONG_STEP_LEN = 120
TAG_LOOKBACK = 3
GLOBAL_TAGS_SCAN_LIMIT = 50

# Noise controls (tunable)
ENABLE_MISSING_TAGS = False
ENABLE_NO_SCENARIO_DESCRIPTION = False
MIN_NUMERIC_FOR_FLAG = 10               # ignore numeric literals <= this value
FLAG_NUMERIC_IN_TABLES = False          # << disabled to avoid noisy table flags
CONTEXT_SENSITIVE_LITERALS = True       # only flag quoted literals in relevant contexts
IGNORE_PLACEHOLDER_LITERALS = True      # << skip "<param>" even if quoted

# Context words that justify flagging quoted literals as "hard-coded data"
LITERAL_CONTEXT_RE = re.compile(
    r'\b(login|sign[- ]?in|user(name)?|email|password|pass|credential|token|api[-_ ]?key|key\b|secret|id\b|file(?:name|path)?|path(?:name)?|dir(ectory)?|folder|url|http|https|write|read|open|contains?|header|bearer)\b',
    re.IGNORECASE
)

# Comparators that make assertions clear
COMPARATOR_RE = re.compile(
    r'\b(equals?|is|are|be|contains?|include[sd]?|must|should\s+(?:be|equal|contain)|==|!=|>=|<=|>|<|match(?:es)?)\b',
    re.IGNORECASE
)

# Load spaCy (used for multi-action verb detection). Optional: falls back to a
# keyword-based heuristic if spacy or its "en_core_web_sm" model isn't installed,
# so the tool still runs on machines without a C/C++ build toolchain.
try:
    import spacy
    try:
        nlp = spacy.load("en_core_web_sm")
    except OSError:
        print('[WARN] spaCy model "en_core_web_sm" not found (run: python -m spacy '
              'download en_core_web_sm). Falling back to keyword-based multi-action detection.')
        nlp = None
except ImportError:
    print("[WARN] spaCy is not installed. Falling back to keyword-based multi-action detection.")
    nlp = None


@lru_cache(maxsize=8192)
def _nlp_doc(text: str):
    """Cache spaCy Doc objects by text. Steps repeat a lot (duplicate steps
    across scenarios/files, plus the multi-action and NER checks that run over
    the same corpus), so caching avoids re-parsing identical strings — the main
    per-step performance cost. Returns None when spaCy is unavailable."""
    return nlp(text) if nlp is not None else None

_MULTI_ACTION_VERBS = (
    "click", "enter", "select", "navigate", "type", "fill", "submit",
    "open", "close", "add", "remove", "update", "delete", "upload",
    "download", "scroll", "hover", "press", "choose", "set", "verify", "check",
    "proceed", "apply", "confirm", "complete", "sign", "log", "view", "browse",
    "search", "load", "save", "edit", "drag", "drop", "toggle", "swipe", "tap",
)
# Matches an action verb and common inflections (click/clicks/clicked/clicking,
# enter/enters/entered/entering, ...) -- calibrated against spaCy's actual
# dependency-parse output (see docs/TESTING_GUIDE.md) which showed the earlier
# exact-word-only matching missed plain "enters"/"clicks" and undercounted
# genuine two-verb steps joined by a bare "and".
_MULTI_ACTION_VERB_RE = re.compile(
    r'\b(?:' + '|'.join(_MULTI_ACTION_VERBS) + r')(?:s|d|ed|ing)?\b', re.IGNORECASE
)
_MULTI_ACTION_STRONG_RE = re.compile(
    r'\band then\b|\band also\b|\badditionally\b|\bthen\b.+\band\b', re.IGNORECASE
)
_MULTI_ACTION_COUNT_THRESHOLD = 2

# ---------------- Gauge-like patterns ----------------
ATX_HEAD_RE     = re.compile(r'^\s*#{1,6}\s+(.+?)\s*$', re.MULTILINE)
# A setext heading underline: "====" (double line) marks the specification
# heading, "----" (single line) a scenario heading. Gauge accepts any length,
# including "==" and "--", so no minimum is imposed; the underline is markup,
# never a step, a comment or text to analyse.
SETEXT_UNDER_RE = re.compile(r'^\s*(=+|-+)\s*$')
# Only "* " lines are Gauge steps. A "- " line is a Markdown list item, which
# Gauge treats as a comment (verified with `gauge validate`: it is not run and
# needs no implementation), so it must not be analysed as a step.
STEP_RE         = re.compile(r'^\s*\*\s+(.*)$', re.MULTILINE)
TAGS_RE         = re.compile(r'^\s*tags:\s*(.+)$', re.IGNORECASE)

# Two-word widget names ("Text Box", "Combo Box", "Drop down", "file field")
# are how Taiko and Selenium specs usually name controls; the single-word list
# alone missed 18 of 41 UI-dependent steps in the 2026-11 development round.
UI_WORDS_RE        = re.compile(
    r'\b(click|tap|button|link|drop[- ]?down|check[- ]?box|radio|text[- ]?field|text[- ]?box|'
    r'text[- ]?area|combo[- ]?box|input\s+field|file\s+field|modal|dialog|slider|toggle)\b',
    re.IGNORECASE)
# NOTE: "should"/"could" were removed after benchmarking (getgauge/gauge-tests):
# "should" is the standard BDD assertion modal ("the file should be created"),
# not an ambiguity signal — it produced 346 false positives in one repo alone.
AMBIGUOUS_WORDS_RE = re.compile(r'\b(some|maybe|etc\.?|perhaps|possibly|often|typically|generally|vague|unclear)\b', re.IGNORECASE)
# A check verb that opens a check: at the start of the step or after
# "and"/"then"/",". "Wait for the system to confirm stock" is not a check.
UNCLEAR_ASSERT_RE  = re.compile(
    r'(?:^|\b(?:and|then)\s+|,\s*)(check|verify|ensure|confirm|assert|validate|test|see)\b', re.IGNORECASE)
# The outcome is stated vaguely: the check says nothing concrete.
VAGUE_OUTCOME_RE   = re.compile(
    r'\b(correctly|properly|as\s+expected|works?|working|fine|ok(?:ay)?|right|appropriately|'
    r'successfully|accordingly)\b', re.IGNORECASE)
# "... files are created" says that something was made, not what to look for.
# Only used for steps with no quoted value, <param> or number.
VAGUE_STATE_END_RE = re.compile(
    r'\b(?:is|are|was|were|has\s+been|have\s+been)\s+(?:created|generated)\s*\.?\s*$', re.IGNORECASE)
# A bare outcome word is a concrete expectation ("... and ensure success").
OUTCOME_WORD_RE    = re.compile(
    r'^\s*(?:in\s+)?(?:the\s+)?(success|failure|pass(?:es)?|fail(?:s|ure)?)\s*\.?\s*$', re.IGNORECASE)
# The expected values follow in a data table or a table parameter.
# The expected value follows directly: 'page navigated to "/windows"',
# 'longitude as "78.04"'. "logged in as <user>" names who, not what is expected.
EXPECTED_VALUE_RE  = re.compile(
    r'(?:\b(?:navigated|redirected|changed|set|updated)\s+to|'
    r'(?<!\bin)(?<!\blogin)(?<!\buser)\s+as)\s+["<]', re.IGNORECASE)
TABLE_EXPECT_RE    = re.compile(r'(?:\b(?:with|following|as\s+follows)|:)\s*$|<table:', re.IGNORECASE)
QUOTED_RE          = re.compile(r'"([^"]*)"')

# A URL, a Windows drive path, or a Unix-style path with a real path shape:
# two or more segments (/tmp/export/x.csv, /api/v2/notarize) or one segment
# with a file extension (/orders.csv). The leading `(?<![\w/])` stops a slash
# inside ordinary text from counting as a path -- "1000 documents/minute" and
# "isolates 3/7 nodes" used to be reported as external file dependencies.
URL_OR_PATH_RE     = re.compile(
    r'(?:(?:https?://|file://)[^\s"]+'
    r'|[A-Za-z]:\\[^\s"]*'
    r'|(?<![\w/])/[\w.\-]+(?:/[\w.\-]+)+/?'
    r'|(?<![\w/])/[\w\-]+\.[A-Za-z0-9]{1,5}\b'
    # relative paths: three or more segments (test/java/impls), or a folder
    # plus a file name with an extension (specs/example.spec)
    r'|(?<![\w/.\-])[\w.\-]+(?:/[\w.\-]+){2,}/?'
    r'|(?<![\w/.\-])[\w.\-]+/(?:[\w.\-]+/)*[\w\-]+\.[A-Za-z][A-Za-z0-9]{0,4}\b)')
# Not part of a name such as "COVID-19" or "tag-2" (preceded by a hyphen).
NUMERIC_LITERAL_RE = re.compile(r'(?<![\w<-])\d+(?:\.\d+)?(?![\w>])')

# Markdown table detectors
TABLE_HEADER_RE    = re.compile(r'^\s*\|.+\|\s*$')
# NOTE: the trailing group is `*` (zero-or-more), not `+`, so single-column
# tables (e.g. "|-----|") are recognized too -- a `+` here would silently
# require 2+ columns and make parse_markdown_tables() blind to 1-column tables.
TABLE_SEP_RE       = re.compile(r'^\s*\|\s*:?-{3,}\s*(\|\s*:?-{3,}\s*)*\|\s*$')

PLACEHOLDER_RE     = re.compile(r'^<[^">]+>$')  # e.g., <haystack>, <url>, <a>

# ---------------- Patterns ported from smell_detector_for_tests.py ----------------
PARAM_NAME_RE       = re.compile(r'<([^<>]+)>')
PARAM_DETECT_RE     = re.compile(r'<[^>]+>')
EMAIL_RE            = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')
NUMERIC_CELL_RE     = re.compile(r'^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$')
# Column names that semantically mean "a person's name" -- unlike "id",
# which is legitimately numeric, a name-like column holding a bare number
# (234456) is a real type mismatch: names are written in letters, IDs are
# not. Explicit prefix list (not blanket "contains 'name'") so unrelated
# words like "rename"/"filename"/"codename" don't false-match.
ALPHA_NAME_HINT_RE  = re.compile(r'(?i)^(?:first|last|full|nick|sur|user|customer|display)?[\s_-]?name$')
ASSERTION_HINT_RE   = re.compile(
    r'\b(verify|assert|check|ensure|confirm|expect|validate|should|must|'
    r'equals?|contains?|displays?|shows?|returns?|is|are|sum|compare)\b',
    re.IGNORECASE,
)
WEAK_SCENARIO_TITLES = {
    "test", "scenario", "temp", "tmp", "asdf", "xxx", "foo", "bar", "new", "sample",
}

LONG_SCENARIO_STEPS   = 10   # structural (step-count) long-scenario threshold
LONG_SPEC_STEPS        = 40   # file-level "Overly Large Specification" threshold
LARGE_TABLE_ROWS       = 15
EXCESSIVE_PARAMS_LIMIT = 5    # a step with MORE than this many <params> is flagged
ASSERTION_ROULETTE_MIN = 6
MISSING_ASSERTION_MIN_STEPS = 4

# Additional patterns for missing smells
VERBOSE_STEP_RE    = re.compile(
    r'\b(in order to|so that|so as to|because|given that|with the (?:purpose|aim|goal) of|'
    r'for the purpose of|in an effort to|due to the fact|which means that|as a way to)\b', re.IGNORECASE)
EMPTY_STEP_RE      = re.compile(r'^\s*\*\s*$')
# Genuine conditional/branching logic only. Deliberately excludes "when"
# (the BDD keyword — every When-step would false-fire) and the modals
# should/could/might/may (those are ambiguity, handled by AMBIGUOUS_WORDS_RE;
# including them here double-flagged the same word as two different smells).
CONDITIONAL_RE     = re.compile(r'\b(if|unless|otherwise|in case|depending on)\b', re.IGNORECASE)
# "check if X", "test if X", "verify whether X" ask a yes/no question -- they are
# checks, not branching logic. Gauge's own sample step "If <a> contains <b>" is
# the same kind of check. Neither is an if/else hidden inside a step.
CHECK_IF_RE        = re.compile(
    r'\b(?:check|test|verify|see|confirm|determine|validate|assert|ensure|find out)'
    r'\s+(?:whether\s+|that\s+)?if$', re.IGNORECASE)
IF_CHECK_TAIL_RE   = re.compile(r'\b(?:contains?|equals?|matches|exists?)\b', re.IGNORECASE)
IF_BRANCH_TAIL_RE  = re.compile(r',|;|\bthen\b|\belse\b|\botherwise\b', re.IGNORECASE)
# Looping control flow. "while" in "wait for a while", "while executing ..."
# (= during; gauge-tests: "Ensure success while executing current project"),
# "until <date>" (a deadline) and "repeat prescription" (a noun) are not loops.
COMPLEX_LOOP_RE    = re.compile(
    r'\b(for (?:each|every)|iterate|loop(?:s|ing)?|(?<!\ba )(?<!\bA )while(?=\s+\w)(?!\s+\w+ing\b)|'
    r'(?:repeat|retry|keep\s+\w+ing|poll)\w*\s+(?:\w+\s+){0,4}?until|'
    r'repeat(?:edly)?(?=\s+(?:the|this|these|steps?|for|until|while|\d|<|it)\b))', re.IGNORECASE)
# A step that is a check, not set-up. ASSERTION_HINT_RE is too broad here: it
# matches "return" in "Configure project to ... return <file>".
OPENS_WITH_CHECK_RE = re.compile(
    r'^\s*(?:verify|check|assert|ensure|confirm|validate|expect)\b|\bshould\b', re.IGNORECASE)
SHARED_SETUP_MIN_STEPS = 2  # identical opening steps that make a redundant precondition
REPETITIVE_RUN_MIN = 3      # consecutive steps that differ only in their values
DEPRECATED_RE      = re.compile(r'\b(deprecated|obsolete|old|legacy|outdated|no longer|retired)\b', re.IGNORECASE)
# Letters outside basic ASCII (é, ç, ü, Cyrillic, CJK, ...). Punctuation and
# symbols such as an em dash, curly quotes or "≠" are NOT a second language;
# matching any non-ASCII character used to flag those as "mixed languages".
MIXED_LANG_RE      = re.compile(r'[^\W\d_\x00-\x7F]+')
OVERLY_COMPLEX_RE  = re.compile(r'\b(algorithm|complex|sophisticated|advanced|intricate)\b', re.IGNORECASE)

# --- Patterns for smells named in the paper's Table 1.1 (gap-closure) ---
SQL_RE = re.compile(
    r'\b(select\s+.+\s+from|insert\s+into|update\s+.+\s+set|delete\s+from|'
    r'drop\s+(?:table|database)|create\s+table|alter\s+table|truncate\s+table|'
    r'union\s+select)\b', re.IGNORECASE)
# "Select the appropriate option from various choices" and "Update the profile
# and set ..." have the SELECT ... FROM / UPDATE ... SET shape but are English.
# Real SQL column lists and table names do not contain articles or filler
# words, so a SELECT/UPDATE match whose column list, or the word right after
# FROM, is one of these is treated as prose.
SQL_PROSE_WORD_RE = re.compile(
    r'\b(the|a|an|this|that|these|those|my|your|our|their|his|her|its|some|any|'
    r'various|several|appropriate|suitable|option|options|item|items|value|values)\b',
    re.IGNORECASE)
SQL_SELECT_RE = re.compile(r'\bselect\s+(.+?)\s+from\s+(\S+)', re.IGNORECASE)
SQL_UPDATE_RE = re.compile(r'\bupdate\s+(.+?)\s+set\b', re.IGNORECASE)
SIDE_EFFECT_VERB_RE = re.compile(
    r'\b(delete|drop|truncate|reset|wipe|purge|remove|overwrite|deploy|restart|'
    r'reboot|shutdown|charge|send|refund|flush)\b', re.IGNORECASE)
SIDE_EFFECT_OBJ_RE = re.compile(
    r'\b(database|db|record|records|table|file|account|accounts|users?|'
    r'production|prod|global|system|email|payment|everything|all\s+data|'
    r'cards?|queues?|shared|cache|inventory)\b', re.IGNORECASE)
# `(?<![:/])//[a-z]` matches an xpath like //div but NOT a URL scheme
# (http://…, preceded by ':') nor the third slash of file:///Users/…, which
# was reported as an xpath. Bare `//\w` and `/html` were removed after
# benchmarking (getgauge/taiko) — they flagged every step containing a URL.
FRAGILE_LOCATOR_RE = re.compile(
    r'(xpath|css\s*=|\bBy\.[A-Za-z]|(?<![:/])//[a-zA-Z]|div\[|span\[|nth-child|'
    r'\[\d+\]/|\.get_element|absolute\s+path|"[#.][A-Za-z][\w-]*"|co-?ordinates|\bby\s+pixels\b)',
    re.IGNORECASE)
CONJUNCTION_RE = re.compile(
    r'\b(and|or|but|then|which|that|because|while|when|if|so)\b', re.IGNORECASE)
NEGATION_RE = re.compile(
    r"\b(not|never|none|cannot|can't|won't|shouldn't|don't|doesn't|isn't|"
    r"aren't|wasn't|weren't|without|no)\b", re.IGNORECASE)
STRONG_ASSERT_RE = re.compile(
    r'\b(verify|check|assert|ensure|confirm|expect|validate|should|must)\b', re.IGNORECASE)
UI_ASSERT_OBJ_RE = re.compile(
    r'\b(colou?rs?|pixels?|px|fonts?|css|style|width|height|alignment|layout|'
    r'placeholder|tooltip|icon|background|border|margin|padding|bold|italic|underlined|'
    r'(?:in|is|turns?)\s+(?:red|green|blue|yellow|orange|grey|gray|black|white))\b', re.IGNORECASE)
SETUP_STEP_RE = re.compile(r'^\s*(given|assume|precondition|setup|before)\b', re.IGNORECASE)
EXTERNAL_DEP_RE = re.compile(
    r'\b(external|third[- ]?party|remote|upstream|downstream|integration|'
    r'micro-?service|webhook|depends\s+on)\b', re.IGNORECASE)
# Restricted to the three high-precision entity types. PRODUCT/FAC/NORP are
# noisy on the small spaCy model (they mislabel ordinary words), which produced
# false "Hard-Coded Named Entity" hits.
NER_LABELS = {"PERSON", "ORG", "GPE"}
# Ordinary words that capitalised step text gets mislabelled as an ORG/GPE
# ("Transaction status is Complete", "Notify billing", "Extra spaces"). A
# single-word entity on this list is ignored; multi-word names are unaffected.
NER_COMMON_WORDS = {
    "complete", "completed", "pending", "success", "successful", "failed", "failure",
    "active", "inactive", "extra", "notify", "submit", "confirm", "cancel", "total",
    "order", "orders", "cart", "status", "home", "admin", "guest", "test", "new",
    "default", "error", "ok", "done", "valid", "invalid", "open", "closed", "save",
}
NER_MODEL_NAMES = ("en_core_web_md", "en_core_web_sm")
# UI widget words that step text capitalises ("Write into TextBox", "Ensure
# Check Box exists") and the NER model then calls an organisation.
NER_UI_WORDS = {
    "box", "textbox", "checkbox", "combobox", "field", "input", "button", "link",
    "dropdown", "drop", "radio", "tab", "element", "page", "window", "dialog",
    "modal", "menu", "label", "text", "list", "table", "frame", "iframe",
}
# A real name is capitalised words, optionally joined by short particles
# ("Bank of America", "Jean de la Fontaine", "J.K. Rowling").
NER_NAME_SHAPE_RE = re.compile(
    r"^[A-Z][\w'.\-]*(?:\s+(?:[A-Z][\w'.\-]*|of|the|and|de|da|del|la|le|van|von|bin|al))*$")

# --- Insufficient Waits: fixed delays and vague timing assumptions ---
# A step that hard-codes how long to wait ("wait 5 seconds", "sleep 2000 ms")
# or waits for an unspecified while ("wait a few seconds") is the flaky-test
# smell: it either wastes time or fails on a slow machine. Merely clicking or
# submitting without the word "wait" is not -- waiting belongs in the step
# implementation, and flagging every click buried the real cases.
_TIME_UNIT = r'(?:ms|millis(?:econds?)?|milliseconds?|s|secs?|seconds?|mins?|minutes?|h|hrs?|hours?)\b'
# The amount may be a number, a number word ("ten seconds") or a <parameter>
# ("sleep for <delaySeconds> seconds") - still a fixed delay, just a
# configurable one.
_WAIT_AMOUNT = (r'(?:\b\d+(?:\.\d+)?|<[^<>]+>|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|'
                r'fifteen|twenty|thirty|forty|fifty|sixty|ninety))')
FIXED_WAIT_RE = re.compile(
    r'\b(?:wait|waits|waiting|sleep|sleeps|pause|pauses|delay|delays|hold)\b'
    r'[^.;]{0,40}?' + _WAIT_AMOUNT + r'\s*' + _TIME_UNIT, re.IGNORECASE)
VAGUE_WAIT_RE = re.compile(
    r'\b(?:wait|sleep|pause)\b\s+(?:for\s+)?(?:a\s+(?:few|couple\s+of)\s+(?:seconds?|moments?|minutes?)|'
    r'a\s+(?:while|bit|moment|second|little)|some\s+(?:time|seconds?)|several\s+seconds?|'
    r'briefly|momentarily)', re.IGNORECASE)
AFTER_DELAY_RE = re.compile(r'\bafter\s+\d+(?:\.\d+)?\s*' + _TIME_UNIT, re.IGNORECASE)

# --- Steps with Missing Assertions: actions never verified later ---
ACTION_STEP_RE = re.compile(
    r'\b(?:click|enter|select|navigate|submit|upload|download|add|remove|delete|'
    r'create|update|place|send|fill|type|press|tap|open|log\s*in|sign\s*in|register|'
    r'checkout|pay|book|save)(?:s|es|ed|d|ing)?\b', re.IGNORECASE)
# A step that states its own expected result ("Add <a> and <b> to get
# <result>", "... results in an error") verifies itself.
RESULT_PHRASE_RE = re.compile(
    r'\b(?:to\s+get|gets|results?\s+in|gives|yields?|to\s+see|to\s+receive|expecting)\b',
    re.IGNORECASE)

# --- Hard-Coded Data (Numeric): HTTP status codes are expected values ---
HTTP_CONTEXT_RE = re.compile(r'\b(?:status|http|https|response|returns?|code)\b', re.IGNORECASE)

# Secret-bearing table columns: flagged even inside a parameter table.
SECRET_COLUMN_RE = re.compile(
    r'\b(?:pass(?:word|wd)?|credential|token|api[-_ ]?key|secret|bearer|pin)\b', re.IGNORECASE)

# Short, verb-only step names that say nothing about the behaviour
# ("Continue", "Proceed", "Use rows").
VAGUE_SHORT_STEP_WORDS = {
    "continue", "proceed", "next", "go", "use", "done", "finish", "start",
    "do", "perform", "execute", "run", "handle", "process", "manage",
}

# ---------------- Helpers ----------------
def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text and text[0] == u'\ufeff':
        text = text.lstrip(u'\ufeff')
    return text

def read_spec_text(path: str) -> str:
    """
    Read a spec/text file, detecting its encoding instead of assuming UTF-8.

    Single source of truth for file reading -- used by both the detector
    (main()) and the dashboard preview (results_to_dashboard()), so a spec
    file's *detected smells* and its *on-screen preview* are always decoded
    the same way.

    Order: BOM sniffing (UTF-8/UTF-16/UTF-32, either endianness) first, since
    a plain "try UTF-8, except latin-1" chain silently mis-decodes UTF-16/32
    files -- Latin-1 maps every byte 0-255 to a character, so it never raises
    UnicodeDecodeError, and the result is a NUL-interleaved garbage string
    that looks like a valid (but empty) file instead of an unreadable one.
    Falls back to UTF-8, then Latin-1, for files with no BOM.
    """
    with open(path, "rb") as f:
        raw = f.read()

    boms = [
        (codecs.BOM_UTF32_LE, "utf-32-le"), (codecs.BOM_UTF32_BE, "utf-32-be"),
        (codecs.BOM_UTF16_LE, "utf-16-le"), (codecs.BOM_UTF16_BE, "utf-16-be"),
        (codecs.BOM_UTF8, "utf-8-sig"),
    ]
    text = None
    for bom, encoding in boms:
        if raw.startswith(bom):
            text = raw.decode(encoding, errors="replace")
            break
    if text is None:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")

    # utf-16/32 (unlike utf-8-sig) don't auto-strip their BOM on decode --
    # normalize so callers never see a leading U+FEFF regardless of encoding.
    return text.lstrip(u'﻿')

def find_global_tags(lines: List[str]) -> bool:
    limit = min(GLOBAL_TAGS_SCAN_LIMIT, len(lines))
    for i in range(limit):
        if TAGS_RE.match(lines[i]):
            return True
        if ATX_HEAD_RE.match(lines[i]):
            break
        if i + 1 < len(lines) and SETEXT_UNDER_RE.match(lines[i + 1]):
            break
    return False

def is_setext_title(lines: List[str], i: int) -> bool:
    """True when line i is the text of a setext heading: a non-blank line that
    is not itself markup (a step, table row, tags line, ATX heading or another
    underline) followed by a line made only of "=" or "-" characters."""
    if i + 1 >= len(lines):
        return False
    title = lines[i].strip()
    if (not title or title.startswith(("#", "|")) or STEP_RE.match(lines[i])
            or TAGS_RE.match(title) or SETEXT_UNDER_RE.match(title)):
        return False
    return bool(SETEXT_UNDER_RE.match(lines[i + 1]))


def is_heading_underline(lines: List[str], i: int) -> bool:
    """True when line i is the "====" / "----" underline of a setext heading."""
    return i > 0 and bool(SETEXT_UNDER_RE.match(lines[i])) and is_setext_title(lines, i - 1)


def find_setext_headings(lines: List[str]) -> List[Tuple[int, str, int]]:
    """(index, title, level) of every setext heading: level 1 ("====", the
    specification heading) or 2 ("----", a scenario heading)."""
    heads = []
    for i in range(len(lines) - 1):
        if is_setext_title(lines, i):
            level = 1 if lines[i + 1].strip().startswith("=") else 2
            heads.append((i, lines[i].strip(), level))
    return heads

def find_atx_headings(lines: List[str]) -> List[Tuple[int, str, int]]:
    """(index, title, level) of every ATX heading: "# " is the specification
    heading (level 1), "## " and deeper are scenario headings (level 2)."""
    heads = []
    for i, line in enumerate(lines):
        m = ATX_HEAD_RE.match(line)
        if m:
            hashes = len(line.strip()) - len(line.strip().lstrip("#"))
            heads.append((i, m.group(1).strip(), 1 if hashes == 1 else 2))
    return heads

def detect_scenarios(lines: List[str]) -> List[Dict[str, Any]]:
    """Split a spec into heading blocks.

    The block under the specification heading ("# Title" / "Title" + "====")
    holds Gauge *context steps*, which run before every scenario; it is not a
    scenario. It is marked `context` (when at least one scenario heading
    follows) so scenario-level rules skip it, while its steps are still checked
    like any other step. A spec with no scenario heading keeps treating its
    single block as the scenario, so its steps are still assessed as a flow."""
    heads = find_atx_headings(lines) + find_setext_headings(lines)
    heads.sort(key=lambda x: x[0])
    scenarios = []
    if not heads:
        return scenarios
    has_scenario_heading = any(level == 2 for _, _, level in heads)
    for idx, (start_idx, title, level) in enumerate(heads):
        end_idx = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        scenarios.append({"title": title or "(unnamed)", "start": start_idx, "end": end_idx,
                          "lines": lines, "level": level,
                          "context": level == 1 and has_scenario_heading})
    return scenarios

def iter_steps(scen: Dict[str, Any]):
    for i in range(scen["start"] + 1, scen["end"]):
        m = STEP_RE.match(scen["lines"][i])
        if m:
            yield {"i": i, "text": m.group(1).strip()}

def has_local_tags(lines: List[str], scen_start: int) -> bool:
    for k in range(1, TAG_LOOKBACK + 1):
        j = scen_start - k
        if j >= 0 and TAGS_RE.match(lines[j].strip()):
            return True
    return False

def description_missing(scen: Dict[str, Any]) -> bool:
    lines = scen["lines"]
    i = scen["start"] + 1
    if i < scen["end"] and is_heading_underline(lines, i):
        i += 1      # the "====" / "----" underline is heading markup, not a description
    while i < scen["end"] and lines[i].strip() == "":
        i += 1
    if i >= scen["end"]:
        return True
    nxt = lines[i].strip()
    if STEP_RE.match(nxt) or TAGS_RE.match(nxt) or ATX_HEAD_RE.match(nxt):
        return True
    if i + 1 < len(lines) and SETEXT_UNDER_RE.match(lines[i + 1]):
        return True
    return False

def step_table(scen: Dict[str, Any], step_line: int) -> List[str]:
    """The lines of the data table attached to the step on this line, if any."""
    lines, k = scen["lines"], step_line + 1
    while k < scen["end"] and not lines[k].strip():
        k += 1
    table = []
    while k < scen["end"] and lines[k].strip().startswith("|"):
        table.append(re.sub(r"\s+", "", lines[k]))
        k += 1
    return table

def shared_setup_length(scenarios: List[Dict[str, Any]]) -> int:
    """How many opening steps are identical (text and data table) in every
    scenario of a spec, up to the first check. 0 for fewer than two scenarios."""
    flows = [[(normalize_step_key(s["text"]), step_table(scen, s["i"]), s["text"])
              for s in iter_steps(scen)] for scen in scenarios]
    if len(flows) < 2:
        return 0
    n = 0
    for same_position in zip(*flows):
        first = same_position[0]
        if OPENS_WITH_CHECK_RE.search(first[2]) or any(f[:2] != first[:2] for f in same_position):
            break
        n += 1
    return n

def redundant_preconditions(scen: Dict[str, Any]) -> bool:
    setup = re.compile(r'^\s*\*\s*(Given|Assume|Precondition)\b', re.IGNORECASE)
    count = 0
    for i in range(scen["start"] + 1, scen["end"]):
        if setup.match(scen["lines"][i]):
            count += 1
            if count > 1:
                return True
    return False

# Existing detection functions
# New detection functions for missing smells
def step_wording_length(step: str) -> int:
    """Length of a step's own wording: quoted argument values count as empty
    quotes. 'Create a scenario "Sample scenario2" in specification "Basic spec
    execution" with ...' is long because of its data, not its wording; the
    2026-11 development round found 13 such false Long Step Name alarms."""
    return len(re.sub(r'"[^"]*"', '""', step.strip()))


def detect_verbose_step_definitions(step):
    """#1 Verbose Step Definitions: explanatory filler ("in order to", "so
    that", "because", "with the purpose of") in a long step. The filler list
    no longer contains when/if/then, which made every long multi-clause step
    "verbose" (8 false alarms in the 2026-11 development round)."""
    return bool(VERBOSE_STEP_RE.search(strip_quoted(step))) and len(step.split()) > 12

def detect_empty_step_definitions(step):
    """Detect empty or nearly empty step definitions"""
    return len(step.strip()) == 0 or step.strip() in ['*', '-', '* ', '- ']

def detect_misleading_step_definitions(step):
    """Detect steps that might be misleading or confusing"""
    # Whole words, outside quoted values: the old substring test read "no" in
    # "now" / "Notify" and "not" inside a quoted value as negations.
    return bool(NEGATION_RE.search(strip_quoted(step))) and len(step.split()) < 5

def conditional_match(step):
    """The first genuine conditional keyword in a step, or None.

    "if" is skipped when it is a yes/no check rather than a branch: "check if",
    "test if", "verify whether ... if", or a step that starts "If X contains Y"
    with no second clause (no comma, "then", "else" or "otherwise")."""
    for m in CONDITIONAL_RE.finditer(step):
        if m.group(0).lower() == "if":
            if CHECK_IF_RE.search(step[:m.end()]):
                continue
            tail = step[m.end():]
            if IF_CHECK_TAIL_RE.search(tail) and not IF_BRANCH_TAIL_RE.search(tail):
                continue
        return m
    return None

def detect_conditional_steps(step):
    """Detect steps with conditional (branching) logic"""
    return conditional_match(step) is not None

GENERIC_OBJECT_WORDS = {
    "element", "elements", "data", "button", "page", "item", "items", "thing", "things",
    "values", "value", "stuff", "it", "this", "that", "field", "something", "details", "info",
}
WHOLE_PAGE_VERBS = {"reload", "refresh"}
DANGLING_END_WORDS = {"to", "on", "at", "into", "onto"}


def detect_nondescriptive_step_names(step):
    """Detect steps with vague or non-descriptive names: a vague verb among the
    first words of a short step, a one/two-word step that is only a vague verb
    ("Continue", "Proceed", "Use rows"), or - since the 2026-11 development
    round - a short step whose only object is a generic word ("Enter data",
    "Click button", "Hover on element", "Open the page") or that stops after a
    preposition ("Scroll to"). Quoted values and <parameters> count as a
    concrete object, so 'Navigate to "url"' is fine."""
    vague_words = ['do', 'perform', 'execute', 'run', 'handle', 'process', 'manage']
    step_words = re.findall(r"[a-z']+", step.lower())
    if not step_words:
        return False
    if len(step_words) <= 2 and step_words[0] in VAGUE_SHORT_STEP_WORDS:
        return True
    if any(word in step_words[:3] for word in vague_words) and len(step.split()) < 4:
        return True
    tokens = re.findall(r"\"[^\"]*\"|<[^<>]*>|[A-Za-z']+", step)
    words = [("VALUE" if t[0] in '"<' else t.lower()) for t in tokens]
    words = [w for w in words if w not in ("the", "a", "an", "some")]
    if len(words) == 2 and words[1] == "page" and words[0] in WHOLE_PAGE_VERBS:
        return False      # "Reload the page" can only mean the current page
    if 2 <= len(words) <= 3:
        return words[-1] in GENERIC_OBJECT_WORDS or words[-1] in DANGLING_END_WORDS
    return False

COMPUTATION_RE = re.compile(
    r'\b(algorithm|calculate|compute|transform|parse|derive|aggregate|convert)s?\b', re.IGNORECASE)


def detect_complicated_step_definitions(step):
    """#12 Complicated Step Definitions: a long step that describes a
    computation. Whole words only: the old substring test matched "process"
    in "fulfillment process" and "calculate" in "is calculated correctly"."""
    return bool(COMPUTATION_RE.search(strip_quoted(step))) and len(step.split()) > 10

EXTERNAL_DATA_SOURCE_RE = re.compile(
    r'\b(?:database|db|api|spreadsheet|data\s+feed|web\s+service)s?\b', re.IGNORECASE)
# csv / json / xml are formats. They are a data source only when the step reads
# from one ("Load the customers from the CSV file"), not when it writes one, or
# carries the data itself ('Respond to <url> with json "{...}"').
DATA_FORMAT_SOURCE_RE = re.compile(
    r'\b(?:from|against|using|load|read|import|fetch|parse|match(?:es)?)\b(?:\s+[^\s"]+){0,5}?\s+'
    r'(?:csv|json|xml)s?\b', re.IGNORECASE)

def detect_steps_with_external_data_sources(step):
    """Detect steps that reference external data sources.

    Whole words only ("db" used to match inside "feedback"), and "table" is no
    longer a keyword: in a Gauge spec "table" means the spec's own data table,
    which is exactly where test data is supposed to live.

    Since the 2026-11 development round, words inside quoted values, URLs and
    file paths ("/api/v2/notarize", "/tmp/export/sign_ops.csv") and the phrase
    "API key" are ignored, and the generic words "service" and "endpoint" are
    no longer keywords ("service fee", "verification endpoint" were false
    alarms); the path itself is reported as External Resource Dependency."""
    clean = URL_OR_PATH_RE.sub(" ", strip_quoted(step))
    clean = re.sub(r'\bapi[-_ ]?keys?\b', ' ', clean, flags=re.IGNORECASE)
    return bool(EXTERNAL_DATA_SOURCE_RE.search(clean) or DATA_FORMAT_SOURCE_RE.search(clean))

UNTESTABLE_RE = re.compile(
    r'\b(sometimes|usually|normally|typically|occasionally|often|frequently|rarely|seldom)\b', re.IGNORECASE)


def detect_untestable_steps(step):
    """#33 Untestable Steps: frequency words describe behaviour no single test
    run can verify. Whole words outside quoted values."""
    return bool(UNTESTABLE_RE.search(strip_quoted(step)))

def detect_verbose_scenario_names(scenario_title):
    """Detect scenario titles that are overly verbose"""
    return len(scenario_title.split()) > 12

def insufficient_wait_match(step):
    """The text of a fixed delay or vague timing assumption in a step, or ""."""
    for rx in (FIXED_WAIT_RE, VAGUE_WAIT_RE, AFTER_DELAY_RE):
        m = rx.search(strip_quoted(step))
        if m:
            return m.group(0)
    return ""

def detect_insufficient_waits(step):
    """#11 Insufficient Waits: the step relies on a fixed delay ("wait 5
    seconds", "sleep 2000 ms", "after 3 seconds") or an unspecified one ("wait
    a few seconds") instead of waiting for a condition. Fixed sleeps are the
    classic source of slow and flaky UI tests."""
    return bool(insufficient_wait_match(step))

def detect_steps_with_formatting(step):
    """Detect steps with inconsistent INTERNAL spacing: a double space or a tab
    between words, or a <parameter> glued to the preceding word
    ("order<orderId>"). Leading/trailing whitespace is intentionally ignored —
    it is invisible, auto-trimmed, and not a design smell; flagging it produced
    446 false positives on getgauge/gauge-tests (trailing spaces on step lines)."""
    inner = step.strip()
    return ('  ' in inner or '\t' in inner
            or bool(re.search(r'[A-Za-z0-9]<[A-Za-z_]', strip_quoted(inner))))

def detect_steps_with_complex_loops(step):
    """Detect steps that involve complex looping logic"""
    return bool(COMPLEX_LOOP_RE.search(step))

def repetitive_step_runs(scen: Dict[str, Any]) -> List[Tuple[int, str, int]]:
    """Runs of REPETITIVE_RUN_MIN or more consecutive steps that are the same
    Gauge step with different values ("Add "pen"", "Add "ink"", "Add "pad""):
    one step with a data table would say the same. Returns (line index, text,
    run length) of the first step of each run.

    This replaced a search for the words again / repeat / duplicate / same.
    All 15 findings of that test on the real projects were false: "Repeat last
    run and ensure success" runs Gauge's own repeat command. Steps that already
    take a table are left out, and so are exact copies, which Duplicate Step
    (Within Scenario) reports."""
    import gauge_parser as gp
    runs, run, run_sig = [], [], None

    def close():
        if len({normalize_step_key(t) for _, t in run}) >= REPETITIVE_RUN_MIN:
            runs.append((run[0][0], run[0][1], len(run)))

    for step in iter_steps(scen):
        sig = None
        if not step_table(scen, step["i"]):
            sig = gp.gauge_step_signature(step["text"])
        if sig is None or sig != run_sig:
            close()
            run, run_sig = [], sig
        if sig is not None:
            run.append((step["i"], step["text"]))
    close()
    return runs

def detect_deprecated_steps(step):
    """Detect steps that reference deprecated functionality"""
    return bool(DEPRECATED_RE.search(step))

def detect_steps_with_mixed_languages(step):
    """Detect steps that mix multiple languages: letters outside basic ASCII
    (é, ç, ü, other scripts). Punctuation such as an em dash is ignored."""
    return bool(MIXED_LANG_RE.search(step))

AMBIGUOUS_QUANTITY_RE = re.compile(
    r'\b(various|multiple|several|many|few|numerous|appropriate|suitable|a\s+number\s+of|'
    r'lots?\s+of|plenty\s+of|a\s+bunch\s+of|enough|sufficient)\b', re.IGNORECASE)


def detect_steps_with_ambiguous_keywords(step):
    """#31 Steps with Ambiguous Keywords: imprecise quantities. Whole words
    outside quoted values, URLs and paths (the old substring test matched
    "few" in "fewer" and words inside "<table:...>" file names)."""
    clean = URL_OR_PATH_RE.sub(" ", re.sub(r'<[^<>]*>', ' ', strip_quoted(step)))
    return bool(AMBIGUOUS_QUANTITY_RE.search(clean))

def find_unverified_actions(steps):
    """#30 Steps with Missing Assertions, judged in scenario context.

    `steps` is one scenario's steps in order ({"i", "text"}). Returns the
    action steps whose effect is never checked: no assertion in the step itself
    and none in any later step of the scenario. An action followed by a check
    ("Submit the order" then "Verify the confirmation is shown") is fine; a
    trailing "Submit the order" with nothing after it is not.

    The caller passes only scenario steps: Gauge context steps (under the spec
    heading, run before every scenario) and teardown steps (after a "___"
    line) set up or clean up, and are checked by the scenarios themselves.

    Scenarios with no assertion at all are left to the scenario-level rule
    "Missing Assertion (Scenario)" when that rule fires (MISSING_ASSERTION_MIN_STEPS
    or more steps), so the same gap is not reported twice."""
    texts = [s["text"] for s in steps]
    if len(texts) < 2:
        return []       # a one-step scenario: that step is the test itself
    checks = [is_assertion_step(t) or bool(RESULT_PHRASE_RE.search(t)) for t in texts]
    if not any(checks) and len(texts) >= MISSING_ASSERTION_MIN_STEPS:
        return []
    out = []
    for k, s in enumerate(steps):
        if checks[k] or not ACTION_STEP_RE.search(strip_quoted(s["text"])):
            continue
        if not any(checks[k + 1:]):
            out.append(s)
    return out

def detect_steps_with_overly_complex_logic(step):
    """Detect steps with overly complex logical operations"""
    return bool(OVERLY_COMPLEX_RE.search(step)) and len(step.split()) > 8

_FAILURE_WORD = r'(?:fail(?:s|ed|ure|ures)?|crash(?:es|ed)?|error(?:s|ed)?|throw(?:s|n)?|break(?:s)?|exceptions?)'
ABSENCE_OF_FAILURE_RE = re.compile(
    r"(?:\bnot|\bnever|n't)\s+(?:\w+\s+)?" + _FAILURE_WORD + r"\b"
    r"|\bno\s+(?:\w+\s+)?(?:errors?|exceptions?|failures?|crash(?:es)?)\b"
    r"|\bwithout\s+(?:any\s+)?(?:\w+\s+)?(?:errors?|exceptions?|failures?|failing|crash(?:es|ing)?)\b",
    re.IGNORECASE)


def detect_incorrect_assertions(step):
    """#27 Steps with Incorrect Assertions: the check asserts that nothing
    went wrong ("does not fail", "raises no error", "completes without
    exceptions") instead of stating the outcome. The old rule knew three
    exact phrases and caught none of the four planted cases."""
    return bool(ABSENCE_OF_FAILURE_RE.search(strip_quoted(step)))

# --- Detectors for smells named in the paper's Table 1.1 (gap-closure) ---
def sql_match(step):
    """The raw-SQL fragment in a step, or "". SELECT ... FROM and UPDATE ...
    SET only count when the column list (and the word after FROM) read like
    SQL identifiers rather than English prose; see SQL_PROSE_WORD_RE."""
    for m in SQL_RE.finditer(step):
        frag = m.group(0)
        sel = SQL_SELECT_RE.match(frag) or SQL_SELECT_RE.match(step[m.start():])
        if sel and (SQL_PROSE_WORD_RE.search(sel.group(1))
                    or SQL_PROSE_WORD_RE.fullmatch(sel.group(2).strip('.,;"\''))):
            continue
        upd = SQL_UPDATE_RE.match(frag)
        if upd and SQL_PROSE_WORD_RE.search(upd.group(1)):
            continue
        return frag
    return ""

def detect_sql_in_step(step):
    """#25 Steps with SQL Queries: raw SQL embedded in a step."""
    return bool(sql_match(step))

def detect_side_effects(step):
    """#19 Steps with Side Effects: a mutating verb acting on shared/persistent
    state (database, account, file, production, ...)."""
    return bool(SIDE_EFFECT_VERB_RE.search(step) and SIDE_EFFECT_OBJ_RE.search(step))

def detect_unmaintainable_steps(step):
    """#18 Unmaintainable Steps: brittle technical detail (xpath/css/By./index)
    baked into the step that makes it fragile to change."""
    return bool(FRAGILE_LOCATOR_RE.search(step))

def detect_hard_to_understand(step):
    """#4 Hard-to-Understand Steps: long step packed with clauses/conjunctions
    (distinct from 'Complicated', which needs an explicit complexity keyword)."""
    words = step.split()
    return len(words) > 12 and len(CONJUNCTION_RE.findall(step)) >= 3

NEGATED_OPPOSITE_RE = re.compile(
    r"(?:\bnot|n't|\bnever)\s+(?:be\s+|been\s+)?(?:un(?!der|til|less)\w{3,}|"
    r"in(?:valid|active|correct|complete|visible|accessible|eligible)|impossible|disabled|"
    r"non-?\w+|missing|absent|hidden|empty|false|wrong)\b", re.IGNORECASE)


def detect_unnecessary_negations(step):
    """#13 Unnecessary Negations: a double negation ("is not unable"), or a
    negated opposite where the positive word exists ("is not inactive" ->
    "is active", "not missing" -> "present").

    Words inside quoted values are ignored, and a plain negative check such as
    "text X does not exist" or "Console should not contain ..." is not a smell:
    the absence IS the expected result (7 false alarms in the 2026-11
    development round). Absence-of-failure checks belong to Incorrect
    Assertions and are not reported twice."""
    clean = strip_quoted(step)
    if ABSENCE_OF_FAILURE_RE.search(clean):
        return False
    if len(NEGATION_RE.findall(clean)) >= 2:
        return True
    return bool(NEGATED_OPPOSITE_RE.search(clean))

def detect_ui_assertions(step):
    """#26 Steps with UI Assertions: asserting on a visual/UI property
    (colour/font/pixel/layout/...) rather than behaviour."""
    return bool(STRONG_ASSERT_RE.search(step) and UI_ASSERT_OBJ_RE.search(step))

VAGUE_STATE_RE = re.compile(
    r'\b(ready|set\s*up|in\s+place|configured|prepared|initiali[sz]ed|properly|correctly|'
    r'as\s+needed|as\s+required|appropriate(?:ly)?|available|exists?|done)\s*\.?\s*$', re.IGNORECASE)


def detect_unclear_setup(step):
    """#10 Unclear Setup Steps: a Given/precondition/setup step that is vague or
    too terse to establish a concrete precondition - including one that only
    says some state is "ready", "set up", "in place" or "configured properly"
    with no concrete value (3 of 4 planted cases were missed before)."""
    if not SETUP_STEP_RE.search(step):
        return False
    if AMBIGUOUS_WORDS_RE.search(step) or len(step.split()) < 4:
        return True
    return bool(VAGUE_STATE_RE.search(step)) and not re.search(r'"[^"]*"|<[^<>]+>', step)

def detect_external_dependencies(step):
    """#17 Steps with External Dependencies: step depends on an external/third-
    party/remote system."""
    return bool(EXTERNAL_DEP_RE.search(step))

def find_hardcoded_named_entities(step_text):
    """NER-based: hard-coded PERSON/ORG/GPE/... literals that should be
    parameterized. Uses spaCy's named-entity recognition (doc.ents).

    Filters out small-model NER noise observed on real specs
    (getgauge/taiko, getgauge/gauge-tests): technical identifiers
    (camelCase / snake_case / ALL-CAPS acronyms), parameter fragments like
    'Function Name>', and weak single-token PERSON labels ('Assert').

    Uses the medium English model when it is installed (it is a dependency of
    the mapping engine): the small model labelled ordinary capitalised words
    such as "Notify" and "Extra" as organisations. Single-word entities on
    NER_COMMON_WORDS are ignored, and non-English steps are skipped (the
    English model cannot read them; Steps with Mixed Languages reports them)."""
    if MIXED_LANG_RE.search(step_text):
        return []
    doc = _ner_doc(step_text)
    if doc is None:
        return []
    hits = []
    for ent in doc.ents:
        if ent.label_ not in NER_LABELS:
            continue
        txt = ent.text.strip()
        if not txt or "<" in txt or ">" in txt:
            continue                       # parameter fragment, not a real name
        if not NER_NAME_SHAPE_RE.match(txt):
            continue                       # "abc", "manifest.json", "tag1 && tag2": not a name
        tokens = txt.split()
        if any(t.lower() in NER_UI_WORDS for t in tokens):
            continue                       # "TextBox", "Input Field": a UI widget, not a name
        if len(tokens) == 1:
            w = tokens[0]
            if ("_" in w or any(c.isdigit() for c in w) or w.isupper()
                    or (w != w.lower() and w[:1].islower())):   # e.g. newSpec, API, x_1
                continue
            if ent.label_ == "PERSON":     # a lone token is too weak a PERSON signal
                continue
            if w.lower().strip(".,;:!?") in NER_COMMON_WORDS:
                continue
            if ent.start == 0:             # "Console should contain ...": a capitalised
                continue                   # first word is grammar, not a proper name
        hits.append((txt, ent.label_))
    return hits


PERSON_CONTEXT_RE = re.compile(
    r'\b(?:name[ds]?|user|customer|person|called|employee|patient|author|member)\s*$', re.IGNORECASE)
PERSON_NAME_SHAPE_RE = re.compile(r'^[A-Z][a-z]+(?:[A-Z][a-z]+)*\d{0,4}(?:\s[A-Z][a-z]+){0,2}$')


def find_quoted_person_names(step_text):
    """Quoted person names that NER cannot see: a capitalised name right after
    "name", "user", "customer" ... ('Sign up a new customer with name "Jann"',
    'Check if the user "Jann18" is logged in'). spaCy's NER missed all six such
    names in the 2026-11 development round because a single quoted token has
    no sentence context. Lower-case values ("username", "newTab") are field or
    tab names, not people."""
    hits = []
    for m in QUOTED_RE.finditer(step_text):
        lit = m.group(1).strip()
        if PERSON_NAME_SHAPE_RE.match(lit) and lit.lower() not in NER_COMMON_WORDS \
                and PERSON_CONTEXT_RE.search(strip_quoted(step_text[:m.start()])):
            hits.append((lit, "PERSON"))
    return hits


_NER_NLP = None
_NER_LOADED = False

def _ner_model():
    """The spaCy pipeline used for named-entity recognition: the first of
    NER_MODEL_NAMES that loads (parser and lemmatizer disabled, NER only),
    falling back to the detector's main model. Loaded once, on first use."""
    global _NER_NLP, _NER_LOADED
    if not _NER_LOADED:
        _NER_LOADED = True
        if nlp is not None:
            for name in NER_MODEL_NAMES:
                try:
                    _NER_NLP = spacy.load(name, disable=["parser", "lemmatizer"])
                    break
                except (OSError, ValueError):
                    continue
            if _NER_NLP is None:
                _NER_NLP = nlp
    return _NER_NLP


@lru_cache(maxsize=8192)
def _ner_doc(text: str):
    model = _ner_model()
    return model(text) if model is not None else None

# NOTE: the step/scenario detectors are invoked directly inside analyze_text().
# The earlier name->function "registry" dicts (additional_step_smells /
# additional_scenario_smells) and the analyze_enhanced_specifications() helper
# were never called and have been removed to avoid a second, drifting source of
# truth for which smells exist.

def _previous_nonblank_line(lines: List[str], i: int) -> Tuple[int, str]:
    j = i - 1
    while j >= 0 and lines[j].strip() == "":
        j -= 1
    return j, (lines[j].rstrip("\n") if j >= 0 else "")

def parse_markdown_tables(lines: List[str], start: int, end: int) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    i = start + 1
    while i < end - 1:
        head_line = lines[i].rstrip("\n")
        sep_line = lines[i + 1].rstrip("\n")
        if TABLE_HEADER_RE.match(head_line) and TABLE_SEP_RE.match(sep_line):
            prev_idx, prev_line = _previous_nonblank_line(lines, i)
            prev_is_step = STEP_RE.match(prev_line) is not None
            prev_has_placeholder = bool(re.search(r'<[^>]+>', prev_line))
            is_param_table = bool(prev_is_step and prev_has_placeholder)

            header = [c.strip() for c in head_line.strip().strip("|").split("|")]
            i += 2
            while i < end:
                line = lines[i].rstrip("\n")
                if not TABLE_HEADER_RE.match(line):
                    break
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) < len(header):
                    cells += [""] * (len(header) - len(cells))
                elif len(cells) > len(header):
                    cells = cells[:len(header)]
                row_text = " | ".join(f"{h}: {v}" for h, v in zip(header, cells))
                rows.append({
                    "header": header,
                    "row": cells,
                    "line": i,
                    "row_text": row_text,
                    "is_param_table": is_param_table
                })
                i += 1
            continue
        i += 1
    return rows

def strip_quoted(text: str) -> str:
    return QUOTED_RE.sub(lambda m: '"' + ' ' * max(0, len(m.group(1))) + '"', text)

_COPULA_LEMMAS = {"be", "have"}
_EXPLICIT_SEQUENCE_RE = re.compile(r'\band then\b|,\s*then\b|;\s*then\b', re.IGNORECASE)


def _is_outcome_check(verb_tok) -> bool:
    """"... and ensure success": a check whose only object is an outcome word
    states the result of the first action, not a second action."""
    if verb_tok.lower_ not in _CHECK_VERBS:
        return False
    rest = verb_tok.doc[verb_tok.i + 1:].text
    return bool(OUTCOME_WORD_RE.match(rest))


def _sentence_has_verb(sent) -> bool:
    return any(t.pos_ in {"VERB", "AUX"} for t in sent)


def _describes_a_thing(verb_tok) -> bool:
    """The verb is part of the description of a noun, not an instruction:
    "with steps TO READ and write", "with FAILED and repeat flags"."""
    if verb_tok.dep_ == "amod":
        return True
    return verb_tok.dep_ in {"relcl", "acl"} and any(
        c.dep_ == "aux" and c.lower_ == "to" for c in verb_tok.children)


def _is_second_instruction(tok) -> bool:
    """A base-form verb joined by "and" to a step whose opening verb spaCy read
    as a noun or adjective ('Alert "Hi" and await accept'). "Drag X and drop on
    Y" is one gesture."""
    if tok.tag_ != "VB" or tok.dep_ != "conj" or tok.head.pos_ in {"VERB", "AUX"}:
        return False
    if tok.i == 0 or tok.nbor(-1).lower_ != "and" or _is_outcome_check(tok):
        return False
    if tok.lower_ in _CHECK_VERBS and not any(t.is_alpha for t in tok.doc[tok.i + 1:]):
        return False      # 'Repeat last run and ensure "SUCCESS"': a quoted outcome
    if any(t.lower_ == "to" and t.tag_ == "TO" for t in tok.doc[:tok.i]):
        return False
    return not (tok.lower_ == "drop" and tok.doc[0].lower_ == "drag")


def is_multiple_actions_step(text: str) -> bool:
    """#22 Steps with Multiple Actions: two verbs joined by a conjunction, an
    explicit sequence ("..., then ..."), or two sentences in one step
    ("Place order for X. The cart should now contain 1 items").

    Not counted (2026-11 development round): two copular statements in one
    assertion ("width is 375 and height is 667" - two checks, not two
    actions) and an action followed by a bare outcome ("Execute the spec and
    ensure success")."""
    clean = strip_quoted(text)
    if _EXPLICIT_SEQUENCE_RE.search(clean):
        return True
    doc = _nlp_doc(clean)
    if doc is not None:
        parts = [p for p in re.split(r'(?<=[.!?;])\s+(?=[A-Z])', clean) if len(p.split()) >= 2]
        # spaCy often tags a sentence-initial imperative ("Place order ...") as
        # a noun, so the action-verb list is consulted as well.
        if len(parts) >= 2 and sum(_sentence_has_verb(_nlp_doc(p)) or bool(ACTION_STEP_RE.search(p))
                                   for p in parts) >= 2:
            return True
        for tok in doc:
            if _is_second_instruction(tok):
                return True
            if tok.pos_ not in {"VERB", "AUX"} or _describes_a_thing(tok):
                continue
            for c in tok.children:
                if c.dep_ != "conj" or c.pos_ not in {"VERB", "AUX"}:
                    continue
                if tok.lemma_ in _COPULA_LEMMAS and c.lemma_ in _COPULA_LEMMAS:
                    continue
                if _is_outcome_check(c):
                    continue
                return True
        return False

    # Heuristic fallback (no spaCy model available): keyword-based, ported
    # from smell_detector_for_tests.py's _detect_multiple_actions().
    lower = clean.lower()
    action_count = len(_MULTI_ACTION_VERB_RE.findall(lower))
    return bool(_MULTI_ACTION_STRONG_RE.search(lower)) or action_count >= _MULTI_ACTION_COUNT_THRESHOLD

def has_ambiguous_words(text: str) -> bool:
    return AMBIGUOUS_WORDS_RE.search(strip_quoted(text)) is not None

def has_ui_dependency(text: str) -> Tuple[bool, str]:
    m = UI_WORDS_RE.search(strip_quoted(text))
    return (m is not None, (m.group(0) if m else ""))

_CHECK_VERBS = {"check", "verify", "ensure", "confirm", "assert", "validate", "test"}
_EXPECT_VERB_RE = re.compile(
    r'\b(is|are|was|were|be|been|has|have|had|equals?|contains?|includes?|matches?|shows?|'
    r'displays?|lists?|returns?|appears?|exists?|gets?|receives?|remains?|stays?|becomes?|'
    r'can|cannot|should|must|will|does|do|did)\b', re.IGNORECASE)


def _states_expectation(rest: str) -> bool:
    """True when the text after a check verb says what is expected: a second
    verb ("the order <id> HAS status <s>", "the alert WAS accepted"), or a
    comparison operator. "Validate the hotel search results for <city>" has
    neither - it names a thing to look at, not the expected result."""
    rest = re.sub(r'<[^<>]*>', ' value ', rest)
    if re.search(r'[=<>]', rest):
        return True
    rest = re.sub(r'"\s*"', ' X ', rest)
    rest = re.sub(r'^\s*(?:that|if|whether)\b', ' ', rest, flags=re.IGNORECASE)
    doc = _nlp_doc(rest.strip())
    if doc is None:
        return bool(_EXPECT_VERB_RE.search(rest))
    for tok in doc:
        if tok.lower_ in _CHECK_VERBS or tok.pos_ not in {"VERB", "AUX"}:
            continue
        if tok.tag_ in {"VBN", "VBG"} and tok.dep_ in {"amod", "acl", "compound"}:
            continue          # "the report generated for ...": a modifier, not a statement
        return True
    return False


def has_unclear_assertion(text: str) -> Tuple[bool, str]:
    """#20 Unclear Assertions: a check (verify / check / ensure / confirm /
    assert / validate / see, or a step starting "Test") that does not say what the
    expected result is.

    Redesigned after the 2026-11 development round, where the old rule (a
    check verb with no comparator word anywhere) raised 37 false alarms and
    caught none of the 7 real cases. A check is now clear when what follows
    the verb states an expectation (a second verb or an operator), is a bare
    outcome ("and ensure success"), or continues in a data table ("verify
    statistics with" + table, "<table:...>"). It is unclear when the outcome
    is vague ("works", "correctly", "as expected"), when the step only says
    that something unnamed "is created" or "is generated", when the verb has nothing
    after it ("Assert Exists"), or when it only names what to look at."""
    clean = strip_quoted(text)
    matches = list(UNCLEAR_ASSERT_RE.finditer(clean))
    if not matches:
        return (False, "")
    m = matches[-1]
    verb = m.group(1)
    if verb.lower() == "test" and clean[:m.start(1)].strip():
        return (False, "")    # "test" only opens a check at the start of a step
    rest = clean[m.end():]
    if TABLE_EXPECT_RE.search(clean.rstrip()):
        return (False, "")
    if VAGUE_OUTCOME_RE.search(rest):
        return (True, verb)
    if VAGUE_STATE_END_RE.search(rest) and not re.search(r'"[^"]*"|<[^<>]+>|\d', text):
        return (True, verb)
    # strip_quoted keeps positions, so the same slice of the original text
    # shows a quoted outcome: 'Repeat last run and ensure "SUCCESS"'.
    if OUTCOME_WORD_RE.match(rest) or OUTCOME_WORD_RE.match(text[m.end():].replace('"', ' ')):
        return (False, "")
    if EXPECTED_VALUE_RE.search(rest):
        return (False, "")
    if len(re.findall(r"[A-Za-z<\"]+", rest)) < 2:
        return (True, verb)   # "Assert Exists": nothing to check against
    if _states_expectation(rest):
        return (False, "")
    return (True, verb)

def has_external_resource(text: str) -> Tuple[bool, str]:
    m = URL_OR_PATH_RE.search(strip_quoted(text))
    return (m is not None, (m.group(0) if m else ""))

def is_http_status_literal(text: str, val: str) -> bool:
    """A whole number 100-599 in a step that talks about an HTTP status /
    response code ("status code is 200", "HTTP 503"). The expected status is
    the assertion itself, not a magic number to parameterize."""
    return (val.isdigit() and len(val) == 3 and 100 <= int(val) <= 599
            and bool(HTTP_CONTEXT_RE.search(text)))

def find_numeric_literals(text: str) -> List[str]:
    clean = re.sub(r'<[^>]+>', ' ', strip_quoted(text))
    clean = URL_OR_PATH_RE.sub(' ', clean)     # digits inside a URL/path are not data
    nums = []
    for m in NUMERIC_LITERAL_RE.finditer(clean):
        val = m.group(0)
        try:
            if float(val) > MIN_NUMERIC_FOR_FLAG and not is_http_status_literal(clean, val):
                nums.append(val)
        except ValueError:
            pass
    return nums

_LIT_URL_RE = re.compile(
    r'^(?:(?:https?|file|ftp)://\S+'
    r'|(?:www\.)?[\w-]+(?:\.[\w-]+)*\.(?:com|org|net|io|edu|gov|co|uk|pk|local|dev|app|info)(?:[:/]\S*)?)$',
    re.IGNORECASE)
_LIT_DRIVE_PATH_RE = re.compile(r'^[A-Za-z]:[\\/]')
_LIT_DATE_RE = re.compile(r'^(?:\d{1,2}/\d{2,4}|\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4})$')
_LIT_SECRET_VALUE_RE = re.compile(r'^(?:pass(?:word|wd)?\d*|p@ss\w*|secret\w*|admin\d+)$', re.IGNORECASE)
CREDENTIAL_CONTEXT_RE = re.compile(
    r'\b(?:password|passwd|pwd|pin|token|secret|credentials?|api[-_ ]?key|username|user\s+name|'
    r'log[- ]?in|sign[- ]?in|cvv|cvc|card(?:\s+number)?|account\s+number|iban|ssn|otp|e-?mail)\b'
    r'[\W_]*(?:\w+\W+){0,3}$', re.IGNORECASE)


def literal_is_sensitive(literal: str) -> bool:
    """The value itself is environment- or person-specific data: a URL or
    domain, an e-mail address, a file path, an ID / key / card-like token
    (letters and digits joined by _ - :, or four or more digits in a row), a
    date, or a password-like value."""
    lit = literal.strip()
    if not lit:
        return False
    if _LIT_URL_RE.match(lit) or EMAIL_RE.search(lit) or _LIT_DRIVE_PATH_RE.match(lit):
        return True
    if URL_OR_PATH_RE.fullmatch(lit) or re.fullmatch(r'/?(?:[\w.\-]+/)+[\w.\-]*\.[A-Za-z0-9]{1,5}', lit):
        return True
    if re.search(r'\d{4,}', lit) or _LIT_DATE_RE.match(lit) or _LIT_SECRET_VALUE_RE.match(lit):
        return True
    # an ID-like code ("INV-2024", "AK_TEST_12345"): letters and a run of two
    # or more digits joined by _ - : ; a name such as "Basic_spec_execution2"
    # or "<p-0>" is not one
    return bool(re.search(r'[A-Za-z]', lit) and re.search(r'\d{2,}', lit) and re.search(r'[_\-:]', lit))


def gauge_wording(step_text: str) -> str:
    """The step's own wording: quoted arguments and <parameters> blanked out
    (same length, so character positions are kept). Those are the two ways
    Gauge passes data to a step, so what remains is the text a step author
    actually wrote."""
    return re.sub(r'<[^<>]*>', lambda m: ' ' * len(m.group(0)), strip_quoted(step_text))


_CREDENTIAL_VALUE_RE = re.compile(
    r'\b(?:password|passwd|pwd|pin|token|secret|api[-_ ]?key|otp|cvv|cvc)'
    r'(?:\s*[=:]\s*|\s+(?:is\s+|of\s+|as\s+)?)'
    r'([^\s",;()<>]+)', re.IGNORECASE)
_NOT_A_VALUE = {
    "and", "or", "with", "for", "to", "in", "on", "the", "a", "an", "is", "be", "field", "box",
    "input", "textbox", "page", "screen", "reset", "again", "should", "must", "will", "was", "are",
    "of", "as", "by", "from", "into", "then", "when", "changed", "entered", "matches", "expired",
}


def find_unquoted_hardcoded_values(step_text: str) -> List[str]:
    """#7 Hard-Coded Data (Gauge-aware, 2026-11-17): data written straight into
    a step's wording, outside Gauge's argument syntax -- the value after a
    credential word ("Log in with password secret123"), a date ("on
    12/05/2026") or an ID-like code ("order INV-2024"). The step can then only
    ever run with that one value.

    Not reported: quoted arguments, <parameters> and table cells. Gauge itself
    requires data to be passed that way, so quoting a value is the remedy, not
    the smell. Unquoted URLs/paths are reported as External Resource
    Dependency, e-mail addresses as Magic Value (Email) and numbers as
    Hard-Coded Data (Numeric), so they are not repeated here."""
    wording = gauge_wording(step_text)
    hits: List[str] = []
    for m in _CREDENTIAL_VALUE_RE.finditer(wording):
        val = m.group(1).strip(".:")
        # A secret value has a digit or a symbol ("secret123", "4321", "P@ss");
        # a plain word after the credential word is ordinary English ("token
        # returned in the payload", "password field").
        if (val and val.lower() not in _NOT_A_VALUE and not val.startswith("-")
                and re.search(r'[\d@#$%^&*!_]', val)):
            hits.append(val)
    for tok in re.findall(r'[^\s",;()]+', wording):
        t = tok.strip(".:!?")
        if not t or "/" in t and not _LIT_DATE_RE.match(t) or "\\" in t or "@" in t:
            continue
        if _LIT_DATE_RE.match(t) or (re.search(r'[A-Za-z]', t) and re.search(r'\d{2,}', t)
                                      and re.search(r'[_\-:]', t)):
            hits.append(t)
    out: List[str] = []
    for h in hits:
        if h not in out:
            out.append(h)
    return out


def should_flag_literal(step_text: str, literal: str, start: Optional[int] = None) -> bool:
    """#7 Hard-Coded Data: a quoted value that is sensitive or environment
    specific (see literal_is_sensitive), or any value that directly follows a
    credential word ('password "s3cret"', 'Log in with customer name "X"').

    Redesigned after the 2026-11 development round. The old rule flagged every
    quoted value in a step containing any of ~30 context words ("contains",
    "write", "open", "id" ...), so expected console messages, UI labels and
    ordinary typed text ('Console should contain "Successfully generated
    html-report"', 'Write "Gopher" into Text Box') were reported: 46 false
    alarms against the adjudicated labels. Gauge passes such arguments by
    design; quoting them is not a smell."""
    if IGNORE_PLACEHOLDER_LITERALS and PLACEHOLDER_RE.match(literal):
        return False
    if not CONTEXT_SENSITIVE_LITERALS:
        return True
    if literal_is_sensitive(literal):
        return True
    if start is None:
        start = step_text.find('"' + literal + '"')
    before = strip_quoted(step_text[:max(start, 0)])
    return bool(literal.strip()) and bool(CREDENTIAL_CONTEXT_RE.search(before))

def add_row(rows, file, scen, line_idx, step_text, smell, matched_text, exact_fix):
    rows.append({
        "file": file,
        "scenario": scen["title"] if scen else "(implicit)",
        "line": (line_idx + 1) if line_idx is not None else "",
        "step_text": step_text or "",
        "smell": smell,
        "matched_text": matched_text or "",
        "exact_fix": exact_fix
    })

def add_smell(rows, file, scenario_title, line_1based, step_text, smell, matched_text, exact_fix):
    """Like add_row(), but takes an already-1-based line number and a plain
    scenario title instead of a scenario dict. Used by the structural/table/
    cross-file detectors ported from smell_detector_for_tests.py."""
    rows.append({
        "file": file,
        "scenario": scenario_title or "(implicit)",
        "line": line_1based if line_1based is not None else "",
        "step_text": step_text or "",
        "smell": smell,
        "matched_text": matched_text or "",
        "exact_fix": exact_fix,
    })

# ---------------- Scenario-structure smells (ported) ----------------
def normalize_step_key(step: str) -> str:
    """Two steps are the same when their wording matches, ignoring case, AND
    their quoted arguments are identical: "Hello world!" and "Hello World!"
    are different test data."""
    parts = re.split(r'("(?:[^"\\]|\\.)*")', step.strip())
    return "".join(p if i % 2 else re.sub(r"\s+", " ", PARAM_NAME_RE.sub("<param>", p.lower()))
                   for i, p in enumerate(parts))

def is_assertion_step(step: str) -> bool:
    return bool(ASSERTION_HINT_RE.search(step))

def detect_scenario_structure_smells(file_name: str, scenarios: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Scenario-level structure: empty scenarios, structurally-long scenarios,
    duplicate steps within a scenario, missing/roulette assertions.

    Scenario TITLES are not judged (supervisor review, 2026-11-17): a heading is
    documentation, not a test step, so "Duplicate Scenario" (same title twice)
    and "Inconsistent Naming" (a generic title) were removed. The block under
    the specification heading holds context steps rather than a scenario, so
    only its duplicate steps are checked."""
    rows: List[Dict[str, Any]] = []

    for idx, scen in enumerate(scenarios):
        if scen["start"] < 0:
            continue  # implicit/no-heading pseudo-scenario
        title = (scen["title"] or "").strip()
        title_line = scen["start"] + 1
        is_context = bool(scen.get("context"))

        steps = [s for s in iter_steps(scen) if s["text"].strip()]

        if not steps:
            if not is_context:
                add_smell(rows, file_name, title, title_line, "",
                          "Empty Scenario", f'Scenario "{title}" has no steps',
                          "Add steps describing the behavior, or remove the empty scenario.")
            continue

        if len(steps) >= LONG_SCENARIO_STEPS and not is_context:
            add_smell(rows, file_name, title, title_line, "",
                      "Long Scenario (Step Count)",
                      f"{len(steps)} steps (limit {LONG_SCENARIO_STEPS - 1})",
                      "Split into smaller, focused scenarios.")

        seen_steps: Dict[str, int] = {}
        for s in steps:
            step_key = normalize_step_key(s["text"])
            step_line = s["i"] + 1
            if step_key in seen_steps:
                add_smell(rows, file_name, title, step_line, s["text"],
                          "Duplicate Step (Within Scenario)",
                          f"Repeats the step first seen on line {seen_steps[step_key]}",
                          "Remove the repeated step or replace it with a data-table-driven step.")
            else:
                seen_steps[step_key] = step_line

        if is_context:
            continue    # context steps are set-up for every scenario, not a scenario
        assertion_steps = [s for s in steps if is_assertion_step(s["text"])]
        if len(steps) >= MISSING_ASSERTION_MIN_STEPS and not assertion_steps:
            add_smell(rows, file_name, title, title_line, "",
                      "Missing Assertion (Scenario)",
                      f'Scenario "{title}" has {len(steps)} steps but no clear verification',
                      "Add a step that verifies the expected outcome (equals/contains/should be...).")

        if len(assertion_steps) >= ASSERTION_ROULETTE_MIN:
            add_smell(rows, file_name, title, title_line, "",
                      "Assertion Roulette",
                      f'Scenario "{title}" has {len(assertion_steps)} assertions',
                      "Split into focused scenarios, each verifying one outcome.")

    return rows

# ---------------- Tag smells (ported) ----------------
def detect_tag_smells(file_name: str, lines: List[str], scenarios: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for scen in scenarios:
        if scen["start"] < 0:
            continue
        # Gauge convention (and every fixture in this repo): "tags: ..." comes
        # AFTER the heading -- optionally after a setext underline and/or blank
        # lines -- not before it. Scan forward, bounded by the scenario's own
        # range so we never cross into the next heading/scenario.
        tags_line_idx = None
        j = scen["start"] + 1
        if j < scen["end"] and SETEXT_UNDER_RE.match(lines[j].strip()):
            j += 1
        while j < scen["end"] and lines[j].strip() == "":
            j += 1
        if j < scen["end"] and TAGS_RE.match(lines[j].strip()):
            tags_line_idx = j
        if tags_line_idx is None:
            continue

        raw = lines[tags_line_idx].strip()
        raw_tags = re.sub(r"^tags\s*:\s*", "", raw, flags=re.IGNORECASE)
        tags = [t.strip() for t in raw_tags.split(",")]
        seen: Dict[str, int] = {}
        for tag in tags:
            name = tag.strip()
            if not name:
                add_smell(rows, file_name, scen["title"], tags_line_idx + 1, "",
                          "Empty Tags", raw,
                          "Tags list contains an empty entry. Remove the trailing/extra comma or add a tag name.")
                continue
            key = name.lower()
            if key in seen:
                add_smell(rows, file_name, scen["title"], tags_line_idx + 1, "",
                          "Duplicate Tags", raw,
                          f'Tag "{name}" is listed more than once. Remove the duplicate tag.')
            else:
                seen[key] = 1
    return rows

# ---------------- Table / Gauge-syntax validation (ported) ----------------
def split_table_cells(line: str) -> Any:
    stripped = line.strip()
    if not stripped.startswith("|"):
        return None
    body = stripped[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    # "\|" is an escaped pipe: part of the cell's text, not a column border.
    return [c.strip() for c in re.split(r"(?<!\\)\|", body)]

def is_separator_row(cells: List[str]) -> bool:
    if not cells:
        return False
    cleaned = [c.replace(" ", "") for c in cells]
    return all(bool(re.fullmatch(r":?-{2,}:?", c)) for c in cleaned)

def is_numeric_cell(value: str) -> bool:
    return bool(NUMERIC_CELL_RE.match(value.strip()))

def iter_table_blocks(lines: List[str]):
    i = 0
    n = len(lines)
    while i < n:
        cells = split_table_cells(lines[i])
        if cells is None:
            i += 1
            continue
        block = []
        while i < n:
            row_cells = split_table_cells(lines[i])
            if row_cells is None:
                break
            block.append((i + 1, lines[i].rstrip("\n"), row_cells))
            i += 1
        if block:
            yield block

def detect_table_and_syntax_issues(file_name: str, lines: List[str]) -> List[Dict[str, Any]]:
    """Malformed tables, inconsistent columns/types, invalid Gauge syntax,
    missing/mismatched step parameters — ported from smell_detector_for_tests.py."""
    rows: List[Dict[str, Any]] = []
    has_heading = False
    has_step = False

    # --- structural syntax scan ---
    for line_num, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped:
            continue

        if stripped.startswith("#"):
            has_heading = True
            if re.match(r"^#+\s*$", stripped):
                add_smell(rows, file_name, None, line_num, "",
                          "Invalid Gauge Syntax", stripped,
                          "Heading marker has no title text. Add a title after the '#' heading marker.")
            continue

        if re.fullmatch(r"=+|-+", stripped) and line_num > 1:
            prev = lines[line_num - 2].strip()
            if prev and not prev.startswith("|") and not STEP_RE.match(prev):
                has_heading = True
            continue

        if STEP_RE.match(line):
            has_step = True
            step = STEP_RE.match(line).group(1).strip()
            # Only flag a genuinely broken parameter bracket. Remove balanced
            # <...> params first, then look for a bracket glued to a word
            # ("<name" unclosed, or "name>" with no open). This ignores arrows
            # and operators (=>, ->, "<", ">", "a > b") that are ordinary text —
            # the old count("<")!=count(">") check flagged 83 such steps in
            # getgauge/gauge-tests (e.g. '...html-report to =>').
            residual = PARAM_DETECT_RE.sub(" ", step)
            if re.search(r'<[A-Za-z_]', residual) or re.search(r'[A-Za-z0-9_]>', residual):
                add_smell(rows, file_name, None, line_num, step,
                          "Invalid Gauge Syntax", stripped,
                          "Step has a broken parameter bracket. Ensure each <param> has a matching '<' and '>'.")
            if re.search(r"<>", step) or re.search(r"<\s+>", step):
                add_smell(rows, file_name, None, line_num, step,
                          "Missing Parameter", stripped,
                          "Step contains an empty parameter placeholder. Name the parameter, e.g. <username>.")
            # A second step marker or a heading marker inside the step text
            # ("* * Verify ...", "* # Checkout"), or an unclosed quote: Gauge
            # cannot read the step as intended.
            if re.match(r"[*#]", step):
                add_smell(rows, file_name, None, line_num, step,
                          "Invalid Gauge Syntax", stripped,
                          "Step text starts with a second '*' or a '#'. Keep one '* ' marker; put headings on their own line.")
            elif len(re.findall(r'(?<!\\)"', step)) % 2:
                add_smell(rows, file_name, None, line_num, step,
                          "Invalid Gauge Syntax", stripped,
                          "Step has an unmatched double quote. Close every quoted argument.")
            if "<<" in step or ">>" in step:
                add_smell(rows, file_name, None, line_num, step,
                          "Invalid Placeholder", stripped,
                          "Step uses invalid nested or malformed placeholders. Use a single pair of angle brackets per parameter, e.g. <param>.")
            continue

        # Two or more stars glued to text ("***** step", "**step") is a broken
        # step marker. Excluded: a Markdown rule (only stars/spaces), and bold
        # text "**Note**". The old condition also excluded every line starting
        # with "***", so "***** not a valid step" was never reported.
        if (re.match(r"^\*{2,}", stripped)
                and not re.fullmatch(r"[*\s]+", stripped)
                and not re.fullmatch(r"\*\*[^*].*?\*\*.*", stripped)):
            add_smell(rows, file_name, None, line_num, "",
                      "Invalid Gauge Syntax", stripped,
                      "Line looks like a corrupted step marker; rewrite as a proper '* step text' line.")

        if "|" in stripped and not stripped.startswith("|") and not TAGS_RE.match(stripped):
            if stripped.count("|") >= 2:
                add_smell(rows, file_name, None, line_num, "",
                          "Malformed Table", stripped,
                          "Table-like line does not start with '|'; start the row with '|' and separate cells with '|'.")

    if any(l.strip() for l in lines) and not has_heading and has_step:
        add_smell(rows, file_name, None, 1, "",
                  "Invalid Gauge Syntax", (lines[0].strip() if lines else "")[:80],
                  "Specification has steps but no heading; add a '# Spec Title' / '## Scenario Title' heading before the steps.")

    # --- table validation ---
    for block in iter_table_blocks(lines):
        header_line, header_raw, header_cells = block[0]
        expected_cols = len(header_cells)

        if expected_cols == 0 or all(c == "" for c in header_cells):
            add_smell(rows, file_name, None, header_line, "",
                      "Malformed Table", header_raw.strip(),
                      "Table header row has no column names. Add column names to the header row.")
            continue

        if len(block) < 2:
            add_smell(rows, file_name, None, header_line, "",
                      "Malformed Table", header_raw.strip(),
                      "Table has a header but no separator or data rows. Add a Markdown separator row (|---|---|) and at least one data row.")
            continue

        sep_line, sep_raw, sep_cells = block[1]
        if not is_separator_row(sep_cells):
            add_smell(rows, file_name, None, sep_line, "",
                      "Malformed Table", sep_raw.strip(),
                      "Table is missing a Markdown separator row (e.g. |---|---|). Insert a separator row directly under the header.")
            data_rows = block[1:]
        else:
            if len(sep_cells) != expected_cols:
                add_smell(rows, file_name, None, sep_line, "",
                          "Inconsistent Columns", sep_raw.strip(),
                          f"Separator has {len(sep_cells)} column(s) but header has {expected_cols}. "
                          "Match the separator column count to the header.")
            data_rows = block[2:]
            if not data_rows:
                add_smell(rows, file_name, None, sep_line, "",
                          "Empty Data Table", sep_raw.strip(),
                          "Table has a header but no data rows. Add at least one data row, or remove the empty table.")

        col_values: List[List[Tuple[int, str]]] = [[] for _ in range(expected_cols)]
        real_data_count = 0

        for row_line, row_raw, row_cells in data_rows:
            if is_separator_row(row_cells):
                continue
            real_data_count += 1

            if len(row_cells) != expected_cols:
                add_smell(rows, file_name, None, row_line, "",
                          "Inconsistent Columns", row_raw.strip(),
                          f"Row has {len(row_cells)} column(s) but header has {expected_cols}. "
                          "Make every row match the header's column count.")

            for col_idx, cell in enumerate(row_cells):
                if cell == "":
                    col_name = (header_cells[col_idx]
                                if col_idx < len(header_cells) and header_cells[col_idx]
                                else f"column {col_idx + 1}")
                    add_smell(rows, file_name, None, row_line, "",
                              "Empty Table Cell", row_raw.strip(),
                              f'Empty value in table column "{col_name}". Fill in the missing value or remove the column.')
                elif col_idx < expected_cols:
                    col_values[col_idx].append((row_line, cell))

            if row_cells and all(c == "" for c in row_cells):
                add_smell(rows, file_name, None, row_line, "",
                          "Empty Table Cell", row_raw.strip(),
                          "Table data row is entirely empty. Remove the blank row.")

        if real_data_count >= LARGE_TABLE_ROWS:
            add_smell(rows, file_name, None, header_line, "",
                      "Large Data Table", header_raw.strip(),
                      f"Data table has {real_data_count} rows (limit {LARGE_TABLE_ROWS - 1}). "
                      "Split the data table into smaller, focused examples.")

        for col_idx, values in enumerate(col_values):
            if not values:
                continue
            numeric = [(ln, v) for ln, v in values if is_numeric_cell(v)]
            non_numeric = [(ln, v) for ln, v in values if not is_numeric_cell(v)]
            col_name = header_cells[col_idx] if col_idx < len(header_cells) else f"column {col_idx + 1}"

            # Name-like column (name/username/firstname/...) holding a bare
            # number is a real type mismatch, independent of row count or
            # any other column: an "id" is legitimately numeric, a "name"
            # is not. Runs regardless of the majority/single-row checks
            # below, since it's judged purely by this column's own meaning.
            if ALPHA_NAME_HINT_RE.match(col_name.strip()):
                for ln, v in numeric:
                    add_smell(rows, file_name, None, ln, "",
                              "Inconsistent Data Type", v,
                              f'Column "{col_name}" looks like a name field but holds the purely numeric value "{v}". '
                              "Use a realistic name value, or rename the column if it's actually an identifier.")

            if numeric and non_numeric and len(numeric) >= len(non_numeric):
                for ln, v in non_numeric:
                    add_smell(rows, file_name, None, ln, "",
                              "Inconsistent Data Type", v,
                              f'Column "{col_name}" is numeric elsewhere but contains non-numeric value "{v}". '
                              "Make the column consistently numeric or consistently text.")
            elif len(values) == 1 and non_numeric:
                # Single-row table: flag only if THIS column's own name hints
                # it should hold a number (a/b/c/x/y/z/n/num*/amount/...).
                #
                # This used to ALSO flag a column if every *other* column in
                # the same row happened to be numeric ("sibling" heuristic) --
                # e.g. a table with `username | password` columns and values
                # `23456 | secret123` would flag "password" as "should be
                # numeric", just because the unrelated username column next
                # to it was a number. Unrelated columns sharing a row (name +
                # password, product + price, ...) have no reason to share a
                # data type, so that heuristic produced real false positives
                # and was removed -- the column's own name is a far more
                # reliable signal than what an unrelated neighbor contains.
                name_compact = col_name.strip()
                numeric_hint = re.fullmatch(
                    r"(?i)a|b|c|x|y|z|n|num\d*|number|count|qty|quantity|amount|price|total|sum",
                    name_compact,
                )
                if numeric_hint:
                    ln, v = values[0]
                    add_smell(rows, file_name, None, ln, "",
                              "Inconsistent Data Type", v,
                              f'Expected a numeric value in column "{col_name}" but found "{v}". '
                              "Make the column consistently numeric or consistently text.")

        # (Hard-Coded URL / Hard-Coded Path in table cells were removed: a data
        # table is Gauge's own syntax for passing test data -- see
        # analyze_table_row.)

    # --- step parameters vs. following data table headers ---
    n = len(lines)
    i = 0
    while i < n:
        m = STEP_RE.match(lines[i])
        if not m:
            i += 1
            continue
        step = m.group(1).strip()
        # "<name>" inside quotes is literal text, not a parameter of this step.
        params = PARAM_NAME_RE.findall(strip_quoted(step))
        if not params:
            i += 1
            continue
        j = i + 1
        while j < n and not lines[j].strip():
            j += 1
        header_cells = split_table_cells(lines[j]) if j < n else None
        if header_cells is None:
            i += 1
            continue
        header_set = {c.strip().lower() for c in header_cells if c.strip()}
        missing = [p for p in params if p.strip().lower() not in header_set]
        if missing:
            add_smell(rows, file_name, None, i + 1, step,
                      "Missing Parameter", lines[i].strip(),
                      "Step parameters " + ", ".join(f"<{p}>" for p in missing) +
                      " are not present as columns in the following data table. "
                      "Add matching columns to the data table, or remove the unused parameter.")
        i += 1

    return rows

# ---------------- Cross-file duplicate step detection (doc Section 6, Smell 1) ----------------
def spec_step_occurrences(path: str, file_id: str) -> List[Dict[str, Any]]:
    """Every step in one .spec file as {file, scenario, line, step_text}: the
    input cross-file duplicate detection needs. Uses the detector's own
    scenario/step parsing, so scenario titles and line numbers match the rows
    analyze_text() emits for the same steps."""
    try:
        lines = normalize_text(read_spec_text(path)).splitlines()
    except OSError:
        return []
    scenarios = detect_scenarios(lines) or [
        {"title": "(implicit)", "start": -1, "end": len(lines), "lines": lines}]
    out = []
    for scen in scenarios:
        for st in iter_steps(scen):
            if st["text"]:
                out.append({"file": file_id, "scenario": scen["title"],
                            "line": st["i"] + 1, "step_text": st["text"]})
    return out


def project_concept_signatures(specs_root: str) -> Set[str]:
    """Gauge step signatures of every concept defined in the project that owns
    specs_root (its parent folder, walked the way Gauge does: concepts may live
    beside specs/, e.g. <root>/concepts)."""
    import gauge_parser as gp
    sigs: Set[str] = set()
    top = os.path.dirname(os.path.abspath(specs_root))
    for dirpath, files in gp._walk_project(top):
        for f in files:
            if f.endswith(".cpt"):
                try:
                    for c in gp.parse_concept_file(os.path.join(dirpath, f)):
                        sigs.add(gp.gauge_step_signature(c.name))
                except OSError:
                    pass
    return sigs


def collect_step_occurrences(specs_root: str, smell_rows: List[Dict[str, Any]] = None,
                             exclude: str = None) -> List[Dict[str, Any]]:
    """All step occurrences under specs_root for cross-file duplicate detection:
    every step of every .spec (parsed from disk), plus the step rows of CSV
    files (their steps exist only as analyzed rows). `exclude` skips one file id.

    Duplicate detection used to look only at the accumulated SMELL rows, so a
    step was considered only if some other detector had already flagged it --
    two identical, otherwise-clean steps in different files were never reported.

    Steps that call a Gauge concept are marked `concept_call`: repeating a
    concept call across specs is the remedy this smell recommends ("extract the
    shared step into a Concept"), not the smell itself, so they still count as
    match partners but are not reported."""
    occ: List[Dict[str, Any]] = []
    concept_sigs = project_concept_signatures(specs_root)
    if os.path.isdir(specs_root):
        for root, _, files in os.walk(specs_root):
            for f in sorted(files):
                if not f.endswith(".spec"):
                    continue
                path = os.path.join(root, f)
                rel = os.path.relpath(path, specs_root).replace(os.sep, "/")
                if rel != exclude:
                    occ.extend(spec_step_occurrences(path, rel))
    for r in smell_rows or []:
        if str(r.get("file", "")).lower().endswith(".csv") and r.get("file") != exclude \
                and isinstance(r.get("step_text"), str) and r["step_text"].strip():
            occ.append(dict(r))
    mark_concept_calls(occ, concept_sigs)
    return occ


def mark_concept_calls(occurrences: List[Dict[str, Any]], concept_sigs: Set[str]) -> None:
    """Set `concept_call` on occurrences whose step invokes a known concept."""
    import gauge_parser as gp
    for o in occurrences:
        o["concept_call"] = gp.gauge_step_signature(str(o.get("step_text", ""))) in concept_sigs


def detect_duplicate_across_files(all_spec_results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Duplicate Step (Cross-File): duplication that a Gauge Concept would remove.
    Input: step occurrences ({file, scenario, line, step_text}; see
    collect_step_occurrences -- smell rows are accepted too and de-duplicated).

    Two kinds of finding, both across different files:

      * Near-copy: a step that says the same thing as a step in another file
        in slightly different words (same content words and argument count;
        see near_copy_key) but is NOT the same Gauge step. "Submit order" /
        "Submit the order" need two step implementations doing one job.
      * Repeated block: DUPLICATE_BLOCK_MIN or more consecutive steps that also
        appear, in the same order, in another file. Reported once per block, on
        its first step. This copy-pasted sequence is what a Concept is for.

    Calling the SAME step (same Gauge signature: identical text apart from
    the values of its "quoted"/<param> arguments) from several specs is
    ordinary reuse -- it is how Gauge is meant to be used -- and is no longer
    reported on its own. Flagging it made this the noisiest rule (e.g. "Log
    out the customer" in 11 specs, 819 findings on four real projects).
    """
    import gauge_parser as gp
    rows = []
    occ = _unique_step_occurrences(all_spec_results)
    if len(occ) < 2:
        return rows
    sigs = [gp.gauge_step_signature(o[3]) for o in occ]
    rows.extend(_near_copy_rows(occ, sigs))
    rows.extend(_repeated_block_rows(occ, sigs))
    return rows


DUPLICATE_BLOCK_MIN = 3     # consecutive steps that make a "repeated block"


def _line_number(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _unique_step_occurrences(all_spec_results):
    """(file, scenario, line, step_text, concept_call) for each distinct step
    occurrence. A step that triggered several smell rows appears several times
    in smell-row input; it is counted once."""
    seen: Set[Tuple[str, Any, str]] = set()
    out = []
    for row in all_spec_results:
        # rows read back via pandas carry NaN (a float) for empty text
        if not isinstance(row.get("step_text"), str) or not row["step_text"].strip():
            continue
        key = (row["file"], row["line"], row["step_text"])
        if key in seen:
            continue
        seen.add(key)
        out.append((row["file"], row["scenario"], row["line"], row["step_text"],
                    bool(row.get("concept_call"))))
    return out


def _repeated_block_rows(occ, sigs):
    """Rows for runs of >= DUPLICATE_BLOCK_MIN consecutive steps (same file and
    scenario) whose signatures also occur consecutively in another file."""
    # Each scenario's steps in line order, as indices into occ.
    by_scen: Dict[Tuple[str, Any], List[int]] = defaultdict(list)
    for k, o in enumerate(occ):
        by_scen[(o[0], o[1])].append(k)
    seqs = []
    for idxs in by_scen.values():
        idxs.sort(key=lambda k: _line_number(occ[k][2]))
        seqs.append(idxs)

    n = DUPLICATE_BLOCK_MIN
    gram_files: Dict[Tuple[str, ...], Set[str]] = defaultdict(set)
    for idxs in seqs:
        for p in range(len(idxs) - n + 1):
            gram_files[tuple(sigs[k] for k in idxs[p:p + n])].add(occ[idxs[0]][0])

    rows = []
    for idxs in seqs:
        file_ = occ[idxs[0]][0]
        covered = [False] * len(idxs)
        partners: List[Set[str]] = [set() for _ in idxs]
        for p in range(len(idxs) - n + 1):
            window = idxs[p:p + n]
            if all(occ[k][4] for k in window):
                continue    # only concept calls: the sequence already uses concepts
            others = gram_files[tuple(sigs[k] for k in window)] - {file_}
            if others:
                for q in range(p, p + n):
                    covered[q] = True
                    partners[q] |= others
        p = 0
        while p < len(idxs):
            if not covered[p]:
                p += 1
                continue
            q = p
            files: Set[str] = set()
            while q < len(idxs) and covered[q]:
                files |= partners[q]
                q += 1
            first, last = occ[idxs[p]], occ[idxs[q - 1]]
            other = sorted(files)
            detail = (f"Steps on lines {first[2]}-{last[2]} ({q - p} steps) are repeated "
                      f"in {other[0]}")
            if len(other) > 1:
                detail += f" (and {len(other) - 1} other file(s))"
            add_smell(rows, first[0], first[1], first[2], first[3],
                      "Duplicate Step (Cross-File)", detail,
                      "Move this repeated sequence of steps into one Gauge Concept (.cpt) "
                      "and call the concept from each spec.")
            p = q
    return rows


# Filler words whose presence or absence does not change what a step does
# ("Submit order" / "Submit the order", "write into" / "write to"). Words that
# DO change the meaning -- in/out, up/down, with/without, back, all, not -- are
# deliberately absent, so "Log in" and "Log out" never match.
NEAR_COPY_FILLER_WORDS = {
    "the", "a", "an", "to", "into", "onto", "of", "for", "on", "at", "from",
    "this", "that", "these", "those", "is", "are", "be", "been", "was", "were",
    "as", "by", "and", "it", "its", "please", "my", "your", "our",
}


def _simple_stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[:-len(suffix)]
    return word


def near_copy_key(signature: str) -> Tuple[int, Tuple[str, ...]]:
    """What a step says, ignoring wording: (argument count, sorted content-word
    stems). Two different Gauge steps with the same key say the same thing in
    slightly different words."""
    words = re.findall(r"[a-z0-9]+", signature.lower().replace("{}", " "))
    return (signature.count("{}"),
            tuple(sorted(_simple_stem(w) for w in words if w not in NEAR_COPY_FILLER_WORDS)))


def _near_copy_rows(occ, sigs):
    """Rows for steps that copy a step in another file with slightly different
    wording: a different Gauge signature (so a second step implementation is
    needed) but the same near_copy_key. One row per occurrence, naming one
    representative partner and how many other files hold a variant.

    This replaced a TF-IDF cosine >= 0.85 test, which also paired steps that
    differ in the one word that matters ("... and ensure success" / "... and
    ensure failure" scored 0.87) and steps that merely shared argument values."""
    groups: Dict[Tuple[int, Tuple[str, ...]], List[int]] = defaultdict(list)
    for k, sig in enumerate(sigs):
        key = near_copy_key(sig)
        if key[1]:
            groups[key].append(k)

    new_rows = []
    for members in groups.values():
        if len({sigs[k] for k in members}) < 2:
            continue        # one wording only: plain reuse
        for i in members:
            if occ[i][4]:
                continue    # a concept call: reuse is the fix, not the smell
            partners = [j for j in members if sigs[j] != sigs[i] and occ[j][0] != occ[i][0]]
            if not partners:
                continue
            best = partners[0]
            other_files = {occ[j][0] for j in partners}
            detail = f'Near-copy of: "{occ[best][3][:50]}" in {occ[best][0]}'
            if len(other_files) > 1:
                detail += f" (and {len(other_files) - 1} other file(s))"
            add_smell(new_rows, occ[i][0], occ[i][1], occ[i][2], occ[i][3],
                      "Duplicate Step (Cross-File)", detail,
                      "Use one wording for this step in every spec (one step implementation), "
                      "or move it into a Gauge Concept (.cpt).")
    return new_rows

def analyze_table_row(rows_accum, file_name, scen, line_idx, row_text, cells, is_param_table,
                       seen_numbers: Set[Tuple[int, str]], header: List[str] = None):
    """Table cells are data, not instructions, so their wording is not judged:
    a cell such as "some step1" or "Step that throws and continues" is what the
    test passes in. The content checks that used to run here (hard-coded values,
    e-mails, URLs) were removed on 2026-11-17 for the same reason, and the
    multiple-actions and vague-word checks on whole rows after all 14 of their
    findings on the real projects proved false. Table STRUCTURE is checked in
    detect_table_and_syntax_issues.

    What remains is a cell that holds nothing but a vague word ("maybe",
    "etc."): it stands where a test value should be. Parameter tables are
    skipped, because any word can be a legitimate value there."""
    if is_param_table:
        return
    for cell in cells:
        if AMBIGUOUS_WORDS_RE.fullmatch(cell.strip().strip('"')):
            word = cell.strip().strip('"')
            add_row(rows_accum, file_name, scen, line_idx, row_text,
                    "Ambiguous Step (Table Row)", word,
                    f"Replace vague '{word}' with a concrete, testable value in the table.")
            break


_CSV_STEP_COLUMNS = ("step", "step_text", "steps", "action", "test_step")
_CSV_SCENARIO_COLUMNS = ("scenario", "scenario_title", "scenario_name")
_CSV_TAGS_COLUMNS = ("tags", "tag")

def _csv_find_column(df: pd.DataFrame, candidates: Tuple[str, ...]):
    cols_lower = {str(c).strip().lower(): c for c in df.columns}
    for name in candidates:
        if name in cols_lower:
            return cols_lower[name]
    return None

def _csv_cell(rec, col) -> str:
    if col is None:
        return ""
    val = rec.get(col) if hasattr(rec, "get") else rec[col]
    return "" if (val is None or (isinstance(val, float) and pd.isna(val))) else str(val).strip()

def analyze_csv_rows(file_name: str, df: pd.DataFrame) -> List[Dict[str, Any]]:
    """
    Analyze CSV "spec data". If the CSV has a recognizable step column
    (step/step_text/steps/action/test_step -- case-insensitive), each row is
    treated as a real Gauge step: synthesize a spec-formatted text from the
    rows (grouping by a scenario/tags column when present) and run it through
    analyze_text(), so a CSV gets the SAME 54-type detector coverage a .spec
    file gets, not just the old external-resource-only check.

    Falls back to the original generic (external-resource-only) scan for
    CSVs that don't look like spec data, so arbitrary/legacy CSV fixtures
    keep working unchanged.
    """
    step_col = _csv_find_column(df, _CSV_STEP_COLUMNS)
    if step_col is None:
        return _analyze_csv_rows_generic(file_name, df)

    scenario_col = _csv_find_column(df, _CSV_SCENARIO_COLUMNS)
    tags_col = _csv_find_column(df, _CSV_TAGS_COLUMNS)

    lines: List[str] = [f"# {file_name}", "=" * (len(file_name) + 2), ""]
    # synthetic 1-based line number -> 1-based CSV row (header row = 1, so the
    # first data row is 2, matching what a user sees if they open it in Excel)
    line_to_csv_row: Dict[int, int] = {}
    current_scenario = None

    for i, rec in df.iterrows():
        csv_row_num = int(i) + 2 if isinstance(i, (int,)) or str(i).isdigit() else None
        step_text = _csv_cell(rec, step_col)
        if not step_text:
            continue

        scen_val = _csv_cell(rec, scenario_col) or "CSV Scenario"
        if scen_val != current_scenario:
            current_scenario = scen_val
            lines.append(f"## {scen_val}")
            if csv_row_num is not None:
                # Scenario-/tag-level smells (Duplicate Tags, Long Scenario,
                # Missing Assertion (Scenario), ...) anchor to this heading
                # line, not a step line -- map it too, or those smells would
                # report a raw synthetic-text line number that means nothing
                # in the original CSV.
                line_to_csv_row[len(lines)] = csv_row_num
            tag_val = _csv_cell(rec, tags_col)
            if tag_val:
                lines.append(f"tags: {tag_val}")
                if csv_row_num is not None:
                    line_to_csv_row[len(lines)] = csv_row_num
            lines.append("")

        lines.append(f"* {step_text}")
        if csv_row_num is not None:
            line_to_csv_row[len(lines)] = csv_row_num

    synthetic_text = "\n".join(lines)
    rows = analyze_text(file_name, synthetic_text)

    # Remap synthetic-text line numbers back to real CSV row numbers so the
    # dashboard/CSV report point at the row a user would actually look for.
    _line_ref_re = re.compile(r'\bline (\d+)\b')

    def _remap_line_refs(text: str) -> str:
        # A few detectors (Duplicate Scenario, Duplicate Step (Within
        # Scenario)) embed a line number *inside* their message text, e.g.
        # "first seen on line 4" -- not just in the row's own `line` field.
        # Those need remapping too, or a CSV upload would point at the wrong
        # row for the *referenced* occurrence even though the smell's own
        # row is correct.
        def sub(m):
            n = int(m.group(1))
            return f"line {line_to_csv_row[n]}" if n in line_to_csv_row else m.group(0)
        return _line_ref_re.sub(sub, text)

    for row in rows:
        synth_line = row.get("line")
        if isinstance(synth_line, int) and synth_line in line_to_csv_row:
            row["line"] = line_to_csv_row[synth_line]
        if row.get("matched_text"):
            row["matched_text"] = _remap_line_refs(row["matched_text"])

    return rows

def _analyze_csv_rows_generic(file_name: str, df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Fallback for CSVs with no recognizable step column. Such a file is a
    Gauge data table (<table:file.csv>): its cells are test data, which is
    where Gauge wants data to live, so their values are not reported as
    hard-coded data or external resources (2026-11-17). Only rows that cannot
    be read are reported."""
    rows: List[Dict[str, Any]] = []
    scen = {"title": f"CSV: {file_name}", "start": -1, "end": 0, "lines": []}
    for i, rec in df.iterrows():
        try:
            for col in df.columns:
                _ = "" if pd.isna(rec[col]) else str(rec[col])
        except Exception as e:
            add_row(rows, file_name, scen, i, "", "CSV Row Parse Error", str(e),
                    "Inspect this row for malformed data or unexpected types.")
    return rows

def analyze_text(file_name: str, text: str) -> List[Dict[str, Any]]:
    text = normalize_text(text)
    lines = text.splitlines()
    rows: List[Dict[str, Any]] = []

    scenarios = detect_scenarios(lines)
    if not scenarios:
        scenarios = [{"title": "(implicit)", "start": -1, "end": len(lines), "lines": lines}]

    global_tags = find_global_tags(lines)
    # Gauge teardown steps follow a line of three or more underscores.
    teardown_at = next((k for k, ln in enumerate(lines) if re.fullmatch(r"\s*_{3,}\s*", ln)), None)

    # Set-up repeated at the start of every scenario belongs in the spec's
    # context steps (the steps above the first scenario), which Gauge runs
    # before each one. The Given/Assume rule below cannot see it, because Gauge
    # specs do not use those keywords. Reported once, on the first scenario.
    real_scenarios = [c for c in scenarios if c["start"] >= 0 and not c.get("context")]
    shared_setup = shared_setup_length(real_scenarios)
    if shared_setup >= SHARED_SETUP_MIN_STEPS:
        add_row(rows, file_name, real_scenarios[0], real_scenarios[0]["start"], "",
                "Redundant Preconditions",
                f"The first {shared_setup} steps are the same in all {len(real_scenarios)} scenarios",
                "Move the shared set-up steps above the first scenario as context steps; "
                "Gauge runs them before every scenario.")

    for scen in scenarios:
        steps = list(iter_steps(scen))
        has_real_heading = scen["start"] >= 0
        # The block under the specification heading holds context steps, not a
        # scenario: its steps are checked below, scenario-level rules are not.
        is_context_block = bool(scen.get("context"))

        # Scenario names (headings) and comment lines are documentation, not
        # test steps, so no rule judges their wording. "Verbose Scenario Names"
        # was removed for this reason (supervisor review, 2026-11-17).

        wc = sum(len(s["text"].split()) for s in steps)
        if wc > LONG_SCENARIO_WORDS and not is_context_block:
            add_row(rows, file_name, scen, scen["start"] if has_real_heading else None, "",
                    "Long Scenario", f"{wc} words across steps",
                    "Split into smaller scenarios; keep ~10–15 short steps; move branches to separate scenarios.")

        if ENABLE_MISSING_TAGS and has_real_heading and not is_context_block:
            local = has_local_tags(lines, scen["start"])
            if not (global_tags or local):
                add_row(rows, file_name, scen, scen["start"], "",
                        "Missing Tags", "No tags near this scenario",
                        "Add 'tags: ...' above the scenario title (e.g., 'tags: smoke, login').")

        if ENABLE_NO_SCENARIO_DESCRIPTION and has_real_heading and not is_context_block \
                and description_missing(scen):
            add_row(rows, file_name, scen, scen["start"], "",
                    "No Scenario Description", "Title followed immediately by step/tags/header",
                    "Add a one-line intent under the title describing purpose/outcome before the first step.")

        if has_real_heading and not is_context_block and redundant_preconditions(scen):
            add_row(rows, file_name, scen, scen["start"], "",
                    "Redundant Preconditions", "More than one setup step (Given/Assume/Precondition)",
                    "Consolidate preconditions under a single setup step; use additional '* ' lines for details.")

        for first_line, first_text, run_length in repetitive_step_runs(scen):
            add_row(rows, file_name, scen, first_line, first_text,
                    "Repetitive Steps", f"{run_length} steps in a row differ only in their values",
                    "Replace the run with one step that takes the values from a data table.")

        for step in steps:
            s = step["text"]; i = step["i"]

            # Check for empty step definitions
            if detect_empty_step_definitions(s):
                add_row(rows, file_name, scen, i, s,
                        "Empty Step Definitions", "Empty or nearly empty step",
                        "Provide a meaningful action or assertion for this step.")

            # Check for verbose step definitions
            if detect_verbose_step_definitions(s):
                add_row(rows, file_name, scen, i, s,
                        "Verbose Step Definitions", "Overly verbose explanation",
                        "Simplify step to focus on the essential action without explanatory text.")

            # Check for misleading step definitions
            if detect_misleading_step_definitions(s):
                add_row(rows, file_name, scen, i, s,
                        "Misleading Step Definitions", "Contains negation or confusing language",
                        "Rewrite step to state what should happen positively and clearly.")

            # Check for conditional steps
            cond_m = conditional_match(s)
            if cond_m:
                condition_word = cond_m.group(0)
                add_row(rows, file_name, scen, i, s,
                        "Conditional Steps", condition_word,
                        "Remove conditional logic from steps; create separate scenarios for different conditions.")

            # Check for non-descriptive step names
            if detect_nondescriptive_step_names(s):
                add_row(rows, file_name, scen, i, s,
                        "Non-descriptive Step Names", "Vague action words",
                        "Use specific, descriptive verbs that clearly indicate the action being performed.")

            # Check for complicated step definitions
            if detect_complicated_step_definitions(s):
                add_row(rows, file_name, scen, i, s,
                        "Complicated Step Definitions", "Overly complex logic",
                        "Break down complex logic into simpler, more focused steps.")

            # Check for steps with external data sources
            if detect_steps_with_external_data_sources(s):
                add_row(rows, file_name, scen, i, s,
                        "Steps with External Data Sources", "References external data",
                        "Abstract external data sources behind test fixtures or mock data.")

            # Check for untestable steps
            if detect_untestable_steps(s):
                untestable_word = UNTESTABLE_RE.search(strip_quoted(s)).group(0)
                add_row(rows, file_name, scen, i, s,
                        "Untestable Steps", untestable_word,
                        "Replace probabilistic language with deterministic, verifiable conditions.")

            # Check for insufficient waits
            wait_text = insufficient_wait_match(s)
            if wait_text:
                add_row(rows, file_name, scen, i, s,
                        "Insufficient Waits", wait_text,
                        "Replace the fixed delay with a wait for a condition (an element, a message or a state), "
                        "handled in the step implementation.")

            # Check for formatting issues. Use the raw (unstripped) captured text --
            # `s` has already been .strip()'d by iter_steps(), which would make the
            # leading/trailing-whitespace half of this check permanently dead.
            raw_step_m = STEP_RE.match(scen["lines"][i])
            raw_step_text = raw_step_m.group(1) if raw_step_m else s
            if detect_steps_with_formatting(raw_step_text):
                add_row(rows, file_name, scen, i, s,
                        "Steps with Formatting Issues", "Inconsistent spacing/formatting",
                        "Fix spacing and formatting to maintain consistency.")

            # Check for complex loops
            if detect_steps_with_complex_loops(s):
                loop_word = COMPLEX_LOOP_RE.search(s).group(0) if COMPLEX_LOOP_RE.search(s) else "loop"
                add_row(rows, file_name, scen, i, s,
                        "Steps with Complex Loops", loop_word,
                        "Extract complex looping logic into separate helper methods or data-driven scenarios.")

            # Check for deprecated steps
            if detect_deprecated_steps(s):
                deprecated_word = DEPRECATED_RE.search(s).group(0) if DEPRECATED_RE.search(s) else "deprecated"
                add_row(rows, file_name, scen, i, s,
                        "Deprecated Steps", deprecated_word,
                        "Update or remove references to deprecated functionality.")

            # Check for mixed languages
            if detect_steps_with_mixed_languages(s):
                add_row(rows, file_name, scen, i, s,
                        "Steps with Mixed Languages", "Non-ASCII characters detected",
                        "Use consistent language throughout the specification.")

            # Check for additional ambiguous keywords
            if detect_steps_with_ambiguous_keywords(s):
                add_row(rows, file_name, scen, i, s,
                        "Steps with Ambiguous Keywords", "Additional ambiguous language",
                        "Replace ambiguous terms with specific, measurable criteria.")

            # Check for overly complex logic
            if detect_steps_with_overly_complex_logic(s):
                complex_word = OVERLY_COMPLEX_RE.search(s).group(0) if OVERLY_COMPLEX_RE.search(s) else "complex"
                add_row(rows, file_name, scen, i, s,
                        "Steps with Overly Complex Logic", complex_word,
                        "Simplify complex logic or move it to helper methods.")

            # Check for incorrect assertions
            if detect_incorrect_assertions(s):
                add_row(rows, file_name, scen, i, s,
                        "Incorrect Assertions", "Negative assertion pattern",
                        "Write positive assertions that verify expected behavior rather than absence of failure.")

            # --- Paper Table 1.1 smells (gap-closure) ---
            sql_text = sql_match(s)
            if sql_text:
                add_row(rows, file_name, scen, i, s,
                        "Steps with SQL Queries", sql_text,
                        "Move raw SQL out of the specification into a fixture/helper; the step should describe behavior, not queries.")

            if detect_side_effects(s):
                add_row(rows, file_name, scen, i, s,
                        "Steps with Side Effects", "mutates shared/persistent state",
                        "Isolate side effects (use test data/teardown) so this step doesn't affect other scenarios.")

            if detect_unmaintainable_steps(s):
                add_row(rows, file_name, scen, i, s,
                        "Unmaintainable Steps", FRAGILE_LOCATOR_RE.search(s).group(0),
                        "Avoid brittle locators/indices in the spec; describe intent and keep selectors in the implementation.")

            if detect_hard_to_understand(s):
                add_row(rows, file_name, scen, i, s,
                        "Hard-to-Understand Steps", f"{len(s.split())} words, many clauses",
                        "Rewrite as a short, single-intent step; break compound clauses into separate steps.")

            if detect_unnecessary_negations(s):
                add_row(rows, file_name, scen, i, s,
                        "Unnecessary Negations", "negation in assertion",
                        "Prefer a positive assertion of the expected state over negations (easier to read and verify).")

            if detect_ui_assertions(s):
                add_row(rows, file_name, scen, i, s,
                        "Steps with UI Assertions", UI_ASSERT_OBJ_RE.search(s).group(0),
                        "Assert on behavior/outcome, not visual/UI properties (colour/font/layout), which are brittle.")

            if detect_unclear_setup(s):
                add_row(rows, file_name, scen, i, s,
                        "Unclear Setup Steps", "vague precondition",
                        "State the precondition concretely (what data/state exists) instead of a vague setup.")

            if detect_external_dependencies(s):
                add_row(rows, file_name, scen, i, s,
                        "Steps with External Dependencies", EXTERNAL_DEP_RE.search(s).group(0),
                        "Stub/mock external/third-party dependencies so the test is deterministic and self-contained.")

            # Names are looked for in the step's own wording only: a quoted
            # argument is how Gauge passes data to the step implementation.
            for ent_text, ent_label in find_hardcoded_named_entities(gauge_wording(s)):
                add_row(rows, file_name, scen, i, s,
                        "Hard-Coded Named Entity", f"{ent_text} ({ent_label})",
                        f'Parameterize the hard-coded {ent_label.lower()} "{ent_text}" via <param> and a data table.')

            # Existing checks
            if is_multiple_actions_step(s):
                clean = strip_quoted(s)
                conj_m = re.search(r'\b(and|then)\b', clean, flags=re.IGNORECASE)
                token = conj_m.group(0) if conj_m else "and"
                add_row(rows, file_name, scen, i, s,
                        "Multiple Actions per Step", token,
                        f"Split this step so each action is its own step.\n"
                        f"Before: * {s}\nAfter:\n  * [first action]\n  * [second action]")

            if has_ambiguous_words(s):
                word = AMBIGUOUS_WORDS_RE.search(strip_quoted(s)).group(0)
                add_row(rows, file_name, scen, i, s,
                        "Ambiguous Step", word,
                        "Replace vague terms with a concrete, testable value.")

            # Hard-Coded Data: a value written into the step's wording. Values
            # passed the Gauge way -- a quoted "argument", a <parameter> or a
            # data-table cell -- are Gauge syntax, not a smell (supervisor
            # review, 2026-11-17), so only the unquoted wording is examined.
            for literal in find_unquoted_hardcoded_values(s):
                add_row(rows, file_name, scen, i, s,
                        "Hard-Coded Data", literal,
                        f'"{literal}" is written into the step text. Pass it as a Gauge argument '
                        f'("{literal}") or a <parameter> fed from a data table, so the step can be reused.')

            for num in find_numeric_literals(s):
                add_row(rows, file_name, scen, i, s,
                        "Hard-Coded Data (Numeric)", num,
                        f'Parameterize numeric "{num}" via <param> / Examples, unless it is an intentional constant.')

            ui_hit, ui_word = has_ui_dependency(s)
            if ui_hit:
                add_row(rows, file_name, scen, i, s,
                        "UI Element Dependency", ui_word,
                        f"Abstract UI detail '{ui_word}' into behavior intent.")

            ua_hit, verb = has_unclear_assertion(s)
            if ua_hit:
                add_row(rows, file_name, scen, i, s,
                        "Unclear Assertions", verb,
                        "State explicit, observable result: subject + condition + measurable value.")

            ext_hit, ref = has_external_resource(s)
            if ext_hit:
                add_row(rows, file_name, scen, i, s,
                        "External Resource Dependency", ref,
                        "Abstract file paths/URLs behind fixtures or config.")

            if step_wording_length(s) > LONG_STEP_LEN:
                add_row(rows, file_name, scen, i, s,
                        "Long Step Name", f"step length > {LONG_STEP_LEN} chars",
                        "Break into smaller steps; move incidental detail into data tables/fixtures.")

            # Excessive Parameters (ported from smell_detector_for_tests.py)
            params = PARAM_DETECT_RE.findall(s)
            if len(params) > EXCESSIVE_PARAMS_LIMIT:
                add_row(rows, file_name, scen, i, s,
                        "Excessive Parameters", f"{len(params)} parameters",
                        f"More than {EXCESSIVE_PARAMS_LIMIT} parameters makes a step hard to read. Split into multiple steps.")

            # Hard-coded email address not already caught by the quoted-literal check
            email_m = EMAIL_RE.search(strip_quoted(s))
            if email_m:
                add_row(rows, file_name, scen, i, s,
                        "Magic Value (Email)", email_m.group(0),
                        "Parameterize the email address via <param> and a data table.")

        # Missing assertions need the whole scenario: an action is only
        # unverified if no later step checks its result. Steps directly under
        # the spec heading ("# Spec" / "Spec\n====") are Gauge context steps,
        # run before every scenario, so they are not judged as a flow.
        if steps and not is_context_block:
            scenario_steps = [st for st in steps if st["text"].strip()
                              and (teardown_at is None or st["i"] < teardown_at)]
            for step in find_unverified_actions(scenario_steps):
                add_row(rows, file_name, scen, step["i"], step["text"],
                        "Steps with Missing Assertions", "no check after this action",
                        "Add a step after this action that verifies its result "
                        "(e.g. a confirmation message, a new state or a value).")

        table_rows = parse_markdown_tables(scen["lines"], scen["start"], scen["end"])
        seen_numbers: Set[Tuple[int,str]] = set()
        for tr in table_rows:
            analyze_table_row(
                rows, file_name, scen, tr["line"], tr["row_text"], tr["row"],
                tr.get("is_param_table", False), seen_numbers, header=tr.get("header")
            )

    # ---- File-level structural smells (ported from smell_detector_for_tests.py) ----
    rows.extend(detect_scenario_structure_smells(file_name, scenarios))
    rows.extend(detect_tag_smells(file_name, lines, scenarios))
    rows.extend(detect_table_and_syntax_issues(file_name, lines))

    # Overly Large Specification (doc Section 6, Smell 3)
    total_steps_in_file = sum(1 for _ in STEP_RE.finditer(text))
    if total_steps_in_file > LONG_SPEC_STEPS:
        add_smell(rows, file_name, None, None, "",
                  "Overly Large Specification",
                  f"{total_steps_in_file} steps in one file",
                  "Split into multiple .spec files, one per feature area.")

    return rows


# ---------------- Dashboard output ----------------
_EXTRA_FIELD_BY_SMELL_KEYWORD = (
    ("URL", "url"),
    ("Path", "path"),
    ("Resource", "resource"),
    ("Email", "value"),
    ("Data", "value"),
    ("Numeric", "value"),
    ("Ambiguous", "word"),
    ("Conditional", "keyword"),
)

def _extra_field_for_smell(smell_type: str) -> str:
    for keyword, field in _EXTRA_FIELD_BY_SMELL_KEYWORD:
        if keyword.lower() in smell_type.lower():
            return field
    return "value"

def _smell_row_to_dashboard_smell(row: Dict[str, Any]) -> Dict[str, Any]:
    """Convert one smell_report.csv-style row into the {type, line, reason, detail, ...}
    shape the Flask dashboard (app.py) and its frontend (dashboard/static/app.js) expect."""
    smell_type = row.get("smell", "Unknown")
    entry = {
        "type": smell_type,
        "severity": severity_for(smell_type),
        "line": row.get("line") if row.get("line") != "" else 0,
        "reason": row.get("exact_fix") or "",
        "detail": row.get("step_text") or row.get("matched_text") or "",
    }
    matched = row.get("matched_text")
    if matched:
        entry[_extra_field_for_smell(smell_type)] = matched
    return entry

def _build_dashboard_entry(spec_file: str, file_smells: List[Dict[str, Any]], specs_root: str,
                            analyzed_at: str = None) -> Dict[str, Any]:
    """Build one `tests[]` entry (dashboard schema) for a single file's smell
    rows. Shared by the full-corpus run (results_to_dashboard) and the
    single-file re-analyze path (merge_single_file_results), so both stamp
    the same shape and both refresh startTime/endTime -- that's the "Last
    Analyzed" timestamp the dashboard displays and sorts by.

    Pass a shared `analyzed_at` when building many entries for the same run
    (results_to_dashboard does this) so every file from one batch shares one
    timestamp -- otherwise files processed in a later loop (e.g. the
    zero-smell files, added in a second pass) would each get their own
    datetime.now() and look "more recently analyzed" than files from the
    same run that happened to be processed a moment earlier, which broke
    the dashboard's newest-first sort. Per-file re-analysis omits it so it
    gets its own distinct fresh timestamp, which is the whole point there.
    """
    spec_path = os.path.join(specs_root, spec_file)
    content = ""
    content_hash = ""
    file_mtime = 0
    if os.path.isfile(spec_path):
        try:
            content = read_spec_text(spec_path)
            content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]
            file_mtime = int(os.path.getmtime(spec_path) * 1e9)
        except OSError:
            pass

    smell_details = [_smell_row_to_dashboard_smell(s) for s in file_smells]
    has_smells = len(smell_details) > 0
    now = analyzed_at or datetime.now().isoformat()
    return {
        "name": spec_file,
        "status": "FAILED" if has_smells else "PASSED",
        "message": f"{len(smell_details)} smell(s) detected" if has_smells else "No smells detected",
        "duration": "0.00s",
        "startTime": now,
        "endTime": now,
        "specContent": content,
        "smellDetails": smell_details,
        "contentHash": content_hash,
        "fileMtime": file_mtime,
        "filePath": spec_path,
    }

def results_to_dashboard(smell_rows, specs_root=None, output_file=None):
    """
    Convert smell_report.csv rows (the `results` list built in main()) into the
    test_results.json format that the Flask dashboard (app.py) reads. Called
    automatically at the end of main() — also safe to call standalone.
    """
    if specs_root is None:
        specs_root = SPECS_ROOT
    if output_file is None:
        output_file = DASHBOARD_JSON

    by_file = defaultdict(list)
    for row in smell_rows:
        by_file[row["file"]].append(row)

    # One shared timestamp for every file in this run -- see
    # _build_dashboard_entry's docstring for why per-entry datetime.now()
    # calls broke the "newest analyzed file first" dashboard sort.
    run_timestamp = datetime.now().isoformat()

    tests = [
        _build_dashboard_entry(spec_file, file_smells, specs_root, analyzed_at=run_timestamp)
        for spec_file, file_smells in sorted(by_file.items())
    ]

    # Also add clean spec files that had zero smells. The identifier must be the
    # same specs-root-relative path main() uses, or a nested spec gets a second,
    # duplicate basename-keyed entry with no content alongside its real one.
    detected_files = set(by_file.keys())
    if os.path.isdir(specs_root):
        for root, _, files in os.walk(specs_root):
            for f in sorted(files):
                if not f.endswith(".spec"):
                    continue
                rel = os.path.relpath(os.path.join(root, f), specs_root).replace(os.sep, "/")
                if rel not in detected_files:
                    tests.append(_build_dashboard_entry(rel, [], specs_root, analyzed_at=run_timestamp))

    total = len(tests)
    passed = sum(1 for t in tests if t["status"] == "PASSED")
    failed = total - passed
    payload = {
        "timestamp": datetime.now().isoformat(),
        "statistics": {
            "total": total, "passed": passed, "failed": failed,
            "error": 0, "pass_rate": round(passed / total * 100, 2) if total else 0,
            "execution_time": "0s",
        },
        "tests": tests,
    }
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Dashboard results written to {output_file}")
    return payload

def analyze_one_file_on_disk(path: str, file: str):
    """
    Analyze a single .spec or .csv file already on disk. Returns
    (rows, per_file_count_tuple) -- rows in the smell_report.csv schema, and
    a (file, scenarios, steps, table_rows, issues) tuple for the console
    summary, or (rows, None) if `file` isn't a .spec/.csv (rows will be []).

    This is the exact per-file logic main()'s full-corpus loop uses, pulled
    out so the single-file re-analyze path (analyze_single_file) can reuse it
    instead of duplicating it -- two implementations of "how do I read and
    analyze one file" is exactly the kind of drift that caused the original
    two-tool merge this project needed.
    """
    if file.endswith(".spec"):
        try:
            content = read_spec_text(path)
            rows = analyze_text(file, content)

            lines = normalize_text(content).splitlines()
            scen_cnt = len(detect_scenarios(lines)) or 1
            step_cnt = sum(1 for _ in STEP_RE.finditer("\n".join(lines)))
            table_rows_cnt = 0
            scenarios = detect_scenarios(lines) or [{"title": "(implicit)", "start": -1, "end": len(lines), "lines": lines}]
            for scen in scenarios:
                table_rows_cnt += len(parse_markdown_tables(scen["lines"], scen["start"], scen["end"]))
            return rows, (file, scen_cnt, step_cnt, table_rows_cnt, len(rows))
        except Exception as e:
            rows = [{
                "file": file, "scenario": "(implicit)", "line": "",
                "step_text": "", "smell": "File Parse Error", "matched_text": str(e),
                "exact_fix": "Inspect this .spec for encoding or malformed content."
            }]
            return rows, (file, 0, 0, 0, len(rows))

    elif file.lower().endswith(".csv"):
        try:
            try:
                df = pd.read_csv(path)
            except Exception:
                with open(path, "r", newline="", encoding="utf-8") as f:
                    sample = f.read(2048)
                    f.seek(0)
                    dialect = csv.Sniffer().sniff(sample)
                    reader = csv.reader(f, dialect)
                    rows_list = list(reader)
                if not rows_list:
                    df = pd.DataFrame()
                else:
                    header = rows_list[0]
                    data = rows_list[1:]
                    df = pd.DataFrame(data, columns=header)

            csv_rows = analyze_csv_rows(file, df)
            scen_cnt = 1
            step_cnt = len(df) if not df.empty else 0
            table_rows_cnt = step_cnt
            return csv_rows, (file, scen_cnt, step_cnt, table_rows_cnt, len(csv_rows))
        except Exception as e:
            rows = [{
                "file": file, "scenario": f"CSV: {file}", "line": "",
                "step_text": "", "smell": "CSV Parse Error", "matched_text": str(e),
                "exact_fix": "Check CSV delimiters/encoding; ensure first row is header."
            }]
            return rows, (file, 0, 0, 0, len(rows))

    return [], None

def resolve_spec_ref(target_file: str, specs_root: str) -> Tuple[str, str]:
    """Resolve a spec reference to (relative_id, absolute_path).

    The identifier is the path RELATIVE to specs_root with forward slashes --
    the same key main() writes into smell_report.csv and test_results.json, so
    the per-file re-analyze path updates the right row. basename() was used here,
    which silently broke on nested specs: real Gauge projects keep specs in
    subfolders, so "advanced_topics/rerun/rerun_last.spec" became
    "rerun_last.spec" and was then looked for directly under specs_root.

    Raises FileNotFoundError if the file does not exist, or resolves outside
    specs_root (path-traversal guard, since the reference arrives from a URL)."""
    ref = (target_file or "").replace("\\", "/").lstrip("/")
    root = os.path.abspath(specs_root)
    path = os.path.abspath(os.path.join(root, ref))
    try:
        inside = os.path.commonpath([path, root]) == root
    except ValueError:      # different drives on Windows
        inside = False
    if not inside or not os.path.isfile(path):
        # Fall back to a basename search so older callers (and the upload flow,
        # which passes a bare filename) keep working on nested projects.
        base = os.path.basename(ref)
        for dirpath, _, files in os.walk(root):
            if base in files:
                path = os.path.join(dirpath, base)
                return os.path.relpath(path, root).replace(os.sep, "/"), path
        raise FileNotFoundError(f"{target_file} not found under {specs_root}")
    return os.path.relpath(path, root).replace(os.sep, "/"), path


def analyze_single_file(target_file: str, specs_root: str = None) -> List[Dict[str, Any]]:
    """
    Re-analyze just ONE file (used by the dashboard's per-file "Re-analyze"
    button) instead of the whole specs/ corpus. Much faster for a quick
    spot-check on one file, at one deliberate tradeoff: Duplicate Step
    (Cross-File) is recomputed for THIS file against every other spec's steps
    (read fresh from disk), but the other files' own duplicate entries are not
    rewritten -- if this edit removed a duplicate, the other file still shows
    it until the next full "Analyze All Specs" run.
    """
    if specs_root is None:
        specs_root = SPECS_ROOT
    name, path = resolve_spec_ref(target_file, specs_root)

    fresh_rows, _ = analyze_one_file_on_disk(path, name)

    # Cross-file duplicate check for THIS file: its steps against every other
    # spec's steps, read fresh from disk (cheap: no NLP). Other CSV files' steps
    # exist only as analysed rows, so those come from the last full run's report.
    try:
        prev_csv_rows = []
        if os.path.isfile(OUTPUT_CSV):
            prev = pd.read_csv(OUTPUT_CSV)
            prev = prev[prev["file"].astype(str).str.lower().str.endswith(".csv")
                        & prev["step_text"].notna() & (prev["step_text"] != "")]
            prev_csv_rows = prev.to_dict("records")
        others = collect_step_occurrences(specs_root, prev_csv_rows, exclude=name)
        if name.endswith(".spec"):
            own = spec_step_occurrences(path, name)
        else:
            own = [dict(r) for r in fresh_rows
                   if isinstance(r.get("step_text"), str) and r["step_text"].strip()]
        mark_concept_calls(own, project_concept_signatures(specs_root))
        dup_rows = [r for r in detect_duplicate_across_files(others + own) if r["file"] == name]
        fresh_rows = fresh_rows + dup_rows
    except Exception as e:
        print(f"[WARN] Cross-file duplicate check skipped for {name}: {e}")

    return fresh_rows

def merge_single_file_results(target_file: str, new_rows: List[Dict[str, Any]],
                               specs_root: str = None, output_csv: str = None,
                               output_json: str = None) -> Dict[str, Any]:
    """Merge one file's freshly-analyzed rows into the existing
    smell_report.csv and test_results.json, leaving every other file's
    entries untouched. Returns the updated dashboard payload."""
    if specs_root is None:
        specs_root = SPECS_ROOT
    if output_csv is None:
        output_csv = OUTPUT_CSV
    if output_json is None:
        output_json = DASHBOARD_JSON
    try:
        name, _ = resolve_spec_ref(target_file, specs_root)
    except FileNotFoundError:
        # Merging results for a file that no longer exists (e.g. deleted between
        # analysis and merge): fall back to the reference as given.
        name = (target_file or "").replace("\\", "/").lstrip("/")
    columns = ["file", "scenario", "line", "step_text", "smell", "matched_text", "exact_fix"]

    if os.path.isfile(output_csv):
        existing = pd.read_csv(output_csv)
        existing = existing[existing["file"] != name]
    else:
        existing = pd.DataFrame(columns=columns)
    updated_df = pd.concat([existing, pd.DataFrame(new_rows, columns=columns)], ignore_index=True)
    updated_df.to_csv(output_csv, index=False)

    payload = {"tests": []}
    if os.path.isfile(output_json):
        try:
            with open(output_json, "r", encoding="utf-8") as f:
                payload = json.load(f)
        except (OSError, json.JSONDecodeError):
            payload = {"tests": []}

    tests = [t for t in payload.get("tests", []) if t.get("name") != name]
    tests.append(_build_dashboard_entry(name, new_rows, specs_root))
    tests.sort(key=lambda t: t.get("name", ""))

    total = len(tests)
    passed = sum(1 for t in tests if t["status"] == "PASSED")
    failed = total - passed
    payload = {
        "timestamp": datetime.now().isoformat(),
        "statistics": {
            "total": total, "passed": passed, "failed": failed,
            "error": 0, "pass_rate": round(passed / total * 100, 2) if total else 0,
            "execution_time": "0s",
        },
        "tests": tests,
    }
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Re-analyzed {name}: {len(new_rows)} issue(s). Dashboard results updated in {output_json}")
    return payload

# ---------------- Main ----------------
def main():
    target_file = os.environ.get("TARGET_FILE", "").strip()
    if target_file:
        # Single-file mode: re-analyze just this one file and merge into the
        # existing smell_report.csv / test_results.json, leaving every other
        # file's entries untouched. Used by the dashboard's per-file
        # "Re-analyze" button (see /api/analyze-file in app.py).
        rows = analyze_single_file(target_file, specs_root=SPECS_ROOT)
        merge_single_file_results(target_file, rows, specs_root=SPECS_ROOT)
        return

    if not os.path.isdir(SPECS_ROOT):
        print(f"[WARN] Specs folder not found from here: {os.getcwd()}")
        print(f"       Expected: ./{SPECS_ROOT}/  (set SPECS_ROOT env var to override)")
        pd.DataFrame(columns=["file","scenario","line","step_text","smell","matched_text","exact_fix"]).to_csv(OUTPUT_CSV, index=False)
        print("Smell detection complete — 0 issues found. See smell_report.csv.")
        return

    results: List[Dict[str, Any]] = []
    per_file_counts = []
    total_specs = 0
    total_csvs = 0

    for root, _, files in os.walk(SPECS_ROOT):
        for file in files:
            if not (file.endswith(".spec") or file.lower().endswith(".csv")):
                continue
            path = os.path.join(root, file)
            # Identify a spec by its path RELATIVE to the specs root, not by its
            # bare basename. Real Gauge projects nest specs in subfolders and
            # reuse names -- getgauge/gauge-tests has four different
            # validation.spec files -- and a basename key made them collapse into
            # one dashboard entry whose specContent could not be located
            # (os.path.join(specs_root, basename) does not resolve for a nested
            # file). Forward slashes keep the identifier URL-safe for the
            # /api/analyze-file/<path:filename> route; for a flat specs/ folder
            # this is byte-identical to the old basename.
            rel = os.path.relpath(path, SPECS_ROOT).replace(os.sep, "/")
            rows, count_tuple = analyze_one_file_on_disk(path, rel)
            results.extend(rows)
            if count_tuple:
                per_file_counts.append(count_tuple)
            if file.endswith(".spec"):
                total_specs += 1
            else:
                total_csvs += 1

    # Cross-file duplicate step detection (doc Section 6, Smell 1), over every
    # step in the corpus -- not just steps some other detector already flagged.
    results.extend(detect_duplicate_across_files(collect_step_occurrences(SPECS_ROOT, results)))

    df = pd.DataFrame(results, columns=[
        "file","scenario","line","step_text","smell","matched_text","exact_fix"
    ])
    df.to_csv(OUTPUT_CSV, index=False)

    print(f"[INFO] Scanned .spec files: {total_specs}, .csv files: {total_csvs}")
    print("[INFO] Per-file summary (file | scenarios | steps | table/CSV-rows | issues):")
    for (fname, sc, st, tbl, iss) in per_file_counts:
        print(f"   - {fname:40s} {sc:3d} | {st:4d} | {tbl:5d} | {iss:4d}")
    print(f"Smell detection complete — {len(df)} issues found. Saved: {OUTPUT_CSV}")

    # Write dashboard JSON so the Flask app can show results
    results_to_dashboard(results, specs_root=SPECS_ROOT)

if __name__ == "__main__":
    main()