"""
report_generator.py — Traceability + Smell reports + CLI summary (FR-006).

Produces the two structured outputs the report requires, both as CSV:

  Traceability Report (FR-006-01): every spec step -> mapped implementation,
    similarity, confidence, status, segment.
  Smell Report (FR-006-02/03): every detected smell with type, scenario, step,
    segment, severity (Low/Medium/High), and an actionable refactoring proposal
    (the `exact_fix` text carried by every detector / mapping-smell row).

  CLI summary (FR-006-04): total steps analyzed, mapping coverage, smells per
  type / severity / segment, and total smells.

Cells are formula-injection-safe (leading =/+/-/@ neutralized) and files are
written UTF-8-with-BOM so Excel opens them correctly.
"""

from __future__ import annotations

import csv
import os
from typing import Any, Dict, List, Optional

from mapping_engine import TraceabilityMatrix, DEFAULT_THRESHOLD

# ---- smell severity: single source of truth in severity.py ----
from severity import severity_for  # re-exported for callers/tests

_FORMULA_LEAD = ("=", "+", "-", "@", "\t", "\r")


def _safe(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\x00", "")
    if text[:1] in _FORMULA_LEAD:
        text = "'" + text
    return text


def _write_csv(path: str, header: List[str], rows: List[List[Any]]) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow([_safe(c) for c in r])
    return path


# ---------------- Traceability Report (FR-006-01) ----------------
TRACE_HEADER = ["Spec File", "Scenario", "Segment", "Step Line", "Step Text",
                "Keyword", "Mapped Implementation", "Impl Function", "Impl File",
                "Similarity", "Confidence", "Status"]


def write_traceability_report(matrix: TraceabilityMatrix,
                              path: str = "reports/traceability.csv") -> str:
    rows = []
    for r in matrix.to_rows():
        rows.append([
            r["spec_file"], r["scenario"], r.get("segment", ""), r["step_line"],
            r["step_text"], r["keyword"], r["mapped_implementation"],
            r["impl_function"], r["impl_file"], r["similarity"],
            r["confidence"], r["status"],
        ])
    return _write_csv(path, TRACE_HEADER, rows)


# ---------------- Smell Report (FR-006-02/03) ----------------
SMELL_HEADER = ["Spec File", "Scenario", "Segment", "Line", "Smell Type",
                "Severity", "Step Text", "Detail", "Refactoring Proposal"]


def write_smell_report(smell_rows: List[Dict[str, Any]],
                       path: str = "reports/smell_report.csv") -> str:
    rows = []
    for s in smell_rows:
        rows.append([
            s.get("file", ""), s.get("scenario", ""), s.get("segment", ""),
            s.get("line", ""), s.get("smell", ""),
            severity_for(s.get("smell", "")), s.get("step_text", ""),
            s.get("matched_text", ""), s.get("exact_fix", ""),
        ])
    return _write_csv(path, SMELL_HEADER, rows)


# ---------------- CLI summary (FR-006-04) ----------------
def build_cli_summary(matrix: TraceabilityMatrix,
                      smell_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_type: Dict[str, int] = {}
    by_severity: Dict[str, int] = {"High": 0, "Medium": 0, "Low": 0}
    by_segment: Dict[str, int] = {}
    for s in smell_rows:
        t = s.get("smell", "Unknown")
        by_type[t] = by_type.get(t, 0) + 1
        by_severity[severity_for(t)] = by_severity.get(severity_for(t), 0) + 1
        seg = s.get("segment") or "(none)"
        by_segment[seg] = by_segment.get(seg, 0) + 1
    return {
        "total_steps": matrix.total_steps,
        "mapped": matrix.mapped_count,
        "orphaned": matrix.orphan_count,
        "mapping_coverage": round(matrix.coverage * 100, 1),
        "unmapped_impls": len(matrix.unmapped_impls),
        "total_smells": len(smell_rows),
        "smells_by_type": dict(sorted(by_type.items(), key=lambda kv: -kv[1])),
        "smells_by_severity": by_severity,
        "smells_by_segment": by_segment,
    }


def format_cli_summary(summary: Dict[str, Any]) -> str:
    lines = [
        "=" * 60,
        "  NLP BDD Test-Smell Analysis — Summary",
        "=" * 60,
        f"  Steps analyzed      : {summary['total_steps']}",
        f"  Mapped / Orphaned   : {summary['mapped']} / {summary['orphaned']}",
        f"  Mapping coverage    : {summary['mapping_coverage']}%",
        f"  Unmapped impls      : {summary['unmapped_impls']}",
        f"  Total smells        : {summary['total_smells']}",
        f"  By severity         : High {summary['smells_by_severity'].get('High', 0)}"
        f" | Medium {summary['smells_by_severity'].get('Medium', 0)}"
        f" | Low {summary['smells_by_severity'].get('Low', 0)}",
        "  Smells by type:",
    ]
    for t, n in summary["smells_by_type"].items():
        lines.append(f"      {n:4d}  {t}")
    lines.append("  Smells by segment:")
    for seg, n in summary["smells_by_segment"].items():
        lines.append(f"      {n:4d}  {seg}")
    lines.append("=" * 60)
    return "\n".join(lines)


# ---------------- Orchestration ----------------
def generate_reports(root: Optional[str] = None, result: Optional[Dict[str, Any]] = None,
                     output_dir: str = "reports", threshold: Optional[float] = None,
                     representation: str = "combined", segmenter=None, engine=None,
                     print_summary: bool = True, record_history: bool = False,
                     history_path: str = "history.json", analyst_id: str = "anonymous",
                     duration_seconds: float = 0.0) -> Dict[str, Any]:
    """Run the full pipeline (or accept a pre-computed `result` from
    mapping_smells.full_analysis) and write both CSV reports + return the CLI
    summary and file paths."""
    if result is None:
        import mapping_smells as ms
        result = ms.full_analysis(root, threshold=threshold, representation=representation,
                                  segmenter=segmenter, engine=engine)

    matrix: TraceabilityMatrix = result["matrix"]
    smells = result.get("all_smells") or result.get("mapping_smells") or []

    trace_path = write_traceability_report(matrix, os.path.join(output_dir, "traceability.csv"))
    smell_path = write_smell_report(smells, os.path.join(output_dir, "smell_report.csv"))
    summary = build_cli_summary(matrix, smells)

    if print_summary:
        print(format_cli_summary(summary))
        print(f"\nTraceability report: {trace_path}")
        print(f"Smell report       : {smell_path}")

    out = {
        "traceability_path": trace_path,
        "smell_report_path": smell_path,
        "summary": summary,
    }

    if record_history:
        from usage_history import HistoryManager, build_session_record
        rec = build_session_record(summary, project_path=root or "",
                                   analyst_id=analyst_id,
                                   duration_seconds=duration_seconds)
        HistoryManager(history_path).record_session(rec)
        out["session_id"] = rec.session_id

    return out


if __name__ == "__main__":
    import sys
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    out = sys.argv[2] if len(sys.argv) > 2 else "reports"
    generate_reports(root=root, output_dir=out)
