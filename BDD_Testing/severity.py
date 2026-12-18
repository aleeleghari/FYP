"""
severity.py — single source of truth for smell severity (Low / Medium / High).

Shared by smell_analysis.py (dashboard JSON + reports) and report_generator.py
so both agree on a smell's severity. Anything not listed defaults to Medium.
"""

HIGH_SEVERITY = {
    # structural / correctness
    "Orphaned Step", "Missing Assertion (Scenario)", "Invalid Gauge Syntax",
    "Empty Step Definitions", "Empty Scenario", "Duplicate Scenario",
    "Malformed Table", "Missing Parameter", "Empty Data Table",
    "Incorrect Assertions",
    # hard-coded / sensitive
    "Hard-Coded Data", "Hard-Coded Named Entity",
    # dangerous / brittle
    "Steps with SQL Queries", "Steps with Side Effects", "Unmaintainable Steps",
}

LOW_SEVERITY = {
    "Long Step Name", "Verbose Step Definitions", "Verbose Scenario Names",
    "Steps with Formatting Issues", "Non-descriptive Step Names",
    "Repetitive Steps", "Deprecated Steps", "Steps with Mixed Languages",
    "Steps with Ambiguous Keywords", "Insufficient Waits",
    "Redundant Preconditions", "Inconsistent Naming", "Empty Tags",
    "Duplicate Tags", "Hard-Coded Data (Numeric)", "Large Data Table",
    "Unnecessary Negations",
}


def severity_for(smell_type: str) -> str:
    if smell_type in HIGH_SEVERITY:
        return "High"
    if smell_type in LOW_SEVERITY:
        return "Low"
    return "Medium"
