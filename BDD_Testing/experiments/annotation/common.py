"""Shared definitions for the annotation study (sampling + scoring)."""

from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

REAL_PROJECTS = os.path.join(os.path.dirname(ROOT), "real_projects")
STUDY_DIR = os.path.join(HERE, "study")          # generated workbooks live here
RESULTS = os.path.join(os.path.dirname(HERE), "results")
SEED = 20261113

# Smells a person can judge by reading ONE step. Scenario-, table-, file- and
# corpus-level smells (Long Scenario, Malformed Table, Duplicate Step
# (Cross-File), ...) need context a single line does not show, so they are out
# of scope for step-level labelling and are not scored here. "Steps with
# Missing Assertions" is one of them since the 2026-11 redesign: whether an
# action is verified depends on the steps that come after it.
STEP_SMELLS = [
    "Hard-Coded Data", "Hard-Coded Data (Numeric)", "Hard-Coded Named Entity",
    "Steps with SQL Queries",
    "Ambiguous Step", "Steps with Ambiguous Keywords", "Conditional Steps",
    "Multiple Actions per Step", "Hard-to-Understand Steps", "Unnecessary Negations",
    "Misleading Step Definitions", "Non-descriptive Step Names",
    "Steps with Mixed Languages", "Steps with Formatting Issues",
    "Verbose Step Definitions", "Long Step Name", "Unclear Setup Steps",
    "Untestable Steps", "Deprecated Steps",
    "Unclear Assertions", "Incorrect Assertions",
    "Steps with UI Assertions",
    "UI Element Dependency", "Insufficient Waits", "Unmaintainable Steps",
    "Steps with External Data Sources", "Steps with External Dependencies",
    "Steps with Side Effects",
    "Complicated Step Definitions", "Steps with Overly Complex Logic",
    "Steps with Complex Loops",
    "Excessive Parameters", "Invalid Placeholder", "Invalid Gauge Syntax",
]
CODES = {f"S{i + 1:02d}": name for i, name in enumerate(STEP_SMELLS)}
CODE_OF = {name: code for code, name in CODES.items()}

NO_IMPL = "(no implementation)"
NOT_APPLICABLE = "n/a"

# Workbook layout (sheet "Steps"); the scorer reads these headers by name.
COLUMNS = ["ID", "Repo", "File", "Line", "Scenario", "Step",
           "Smell codes", "Correct implementation", "Notes"]


def parse_codes(cell) -> set:
    """'S03; S12' / 's3, s12' / 'none' / smell names -> set of smell names.
    Raises ValueError on an unknown code so typos are caught, not ignored."""
    if cell is None:
        return set()
    text = str(cell).strip()
    if not text or text.lower() in ("none", "-", "0", "no", "clean"):
        return set()
    out = set()
    for raw in text.replace(",", ";").replace("\n", ";").split(";"):
        tok = raw.strip()
        if not tok:
            continue
        up = tok.upper()
        if up.startswith("S") and up[1:].isdigit():
            code = f"S{int(up[1:]):02d}"
            if code not in CODES:
                raise ValueError(f"unknown smell code {tok!r}")
            out.add(CODES[code])
            continue
        match = [n for n in STEP_SMELLS if n.lower() == tok.lower()]
        if not match:
            raise ValueError(f"unknown smell {tok!r} (use codes S01-S{len(STEP_SMELLS):02d})")
        out.add(match[0])
    return out
