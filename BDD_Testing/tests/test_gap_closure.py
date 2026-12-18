"""Paper–code gap closure: new smell detectors, NER, JSON severity, MD/HTML reports."""

import pytest

import smell_analysis as sa
from severity import severity_for
from export_reports import build_markdown, build_html


def _types(step_line):
    text = "# Test Spec\n## Scenario\n" + step_line + "\n"
    return {r["smell"] for r in sa.analyze_text("t.spec", text)}


# ---------------- new Table 1.1 detectors ----------------
def test_sql_in_step():
    assert "Steps with SQL Queries" in _types('* Run SELECT name FROM users WHERE id = 5')

def test_side_effects():
    assert "Steps with Side Effects" in _types('* Delete all records from the production database')

def test_unmaintainable_steps():
    assert "Unmaintainable Steps" in _types('* Click the element at xpath //div[2]/span[3]')

def test_hard_to_understand():
    assert "Hard-to-Understand Steps" in _types(
        '* Open the page and enter the name and click submit and then verify the result which shows up')

def test_unnecessary_negations():
    assert "Unnecessary Negations" in _types('* Verify the account is not deleted and not archived')

def test_ui_assertions():
    assert "Steps with UI Assertions" in _types('* Verify the login button color is blue')

def test_unclear_setup():
    assert "Unclear Setup Steps" in _types('* Given some setup is ready')

def test_external_dependencies():
    assert "Steps with External Dependencies" in _types('* Call the third-party payment service')

def test_clean_step_triggers_none_of_the_new_smells():
    new = {"Steps with SQL Queries", "Steps with Side Effects", "Unmaintainable Steps",
           "Hard-to-Understand Steps", "Unnecessary Negations", "Steps with UI Assertions",
           "Unclear Setup Steps", "Steps with External Dependencies"}
    assert not (new & _types('* Add two numbers to get a result'))


# ---------------- NER (uses spaCy doc.ents) ----------------
def test_ner_hardcoded_named_entity():
    if sa.nlp is None:
        pytest.skip("spaCy model not available")
    hits = sa.find_hardcoded_named_entities("Log in as Barack Obama")
    assert any(lbl == "PERSON" for _, lbl in hits)
    assert "Hard-Coded Named Entity" in _types('* Log in as Barack Obama')


# ---------------- severity in dashboard JSON ----------------
def test_dashboard_json_includes_severity():
    hi = sa._smell_row_to_dashboard_smell(
        {"smell": "Hard-Coded Data", "line": 1, "exact_fix": "fix", "step_text": "s", "matched_text": "m"})
    assert hi["severity"] == "High"
    lo = sa._smell_row_to_dashboard_smell({"smell": "Long Step Name", "line": 1})
    assert lo["severity"] == "Low"
    med = sa._smell_row_to_dashboard_smell({"smell": "Steps with UI Assertions", "line": 1})
    assert med["severity"] == "Medium"


def test_shared_severity_module():
    assert severity_for("Steps with SQL Queries") == "High"
    assert severity_for("Unnecessary Negations") == "Low"
    assert severity_for("Steps with External Dependencies") == "Medium"


# ---------------- Markdown / HTML reports ----------------
_RESULTS = {
    "timestamp": "2026-07-26T00:00:00",
    "tests": [{
        "name": "a.spec", "status": "FAILED",
        "smellDetails": [
            {"type": "Hard-Coded Data", "severity": "High", "line": 3, "reason": "Parameterize it"},
            {"type": "Steps with SQL Queries", "severity": "High", "line": 5, "reason": "Move SQL out"},
        ],
    }],
}


def test_build_markdown():
    buf, mt, fn = build_markdown(_RESULTS)
    text = buf.read().decode("utf-8")
    assert fn.endswith(".md") and "markdown" in mt
    assert "# Gauge Test-Smell Analysis Report" in text
    assert "Hard-Coded Data" in text and "High" in text
    assert "| Line | Severity | Smell Type | Recommendation |" in text


def test_build_html():
    buf, mt, fn = build_html(_RESULTS)
    html = buf.read().decode("utf-8")
    assert fn.endswith(".html") and "html" in mt
    assert "<table" in html and "Steps with SQL Queries" in html
    assert html.lstrip().startswith("<!doctype html>")


def test_html_escapes_content():
    results = {"tests": [{"name": "x.spec", "status": "FAILED",
               "smellDetails": [{"type": "T", "severity": "Low", "line": 1,
                                 "reason": "<script>alert(1)</script>"}]}]}
    html = build_html(results)[0].read().decode("utf-8")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
