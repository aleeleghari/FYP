"""
mapping_smells.py — mapping-aware smell detection + integration (FR-005).

Sprint 6 folds the Sprint-4 traceability mapping and Sprint-5 segmentation into
smell detection. The existing rule-based detector (smell_analysis.py) already
covers the single-level smells named in FR-005 (ambiguity, duplication, overly
complex, misleading, unclear assertion, hard-coded, UI dependency, multiple
actions). What only becomes visible by comparing the two levels are the
*mapping-level* smells this module adds:

  - Orphaned Step ............ a spec step no implementation maps to
                              (best similarity below the mapping threshold).
  - Weak Step Mapping ........ a step that maps, but only weakly (score below a
                              'confident' level) — a semantic-drift signal
                              between spec wording and step definition.
  - Unmapped Step Implementation .. an @step definition no spec step uses
                              (dead / unreferenced step code).

Rows use the same schema smell_analysis.py emits
(file, scenario, line, step_text, smell, matched_text, exact_fix) plus a
`segment` column (FR-005 asks smells be groupable by segment), so they merge
cleanly into the existing report/dashboard pipeline. `enrich_with_segments()`
back-fills the segment label onto the single-level detector rows too.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import gauge_parser as gp
from mapping_engine import MappingEngine, TraceabilityMatrix, DEFAULT_THRESHOLD, WEAK_MARGIN
from segmentation import Segmenter

# Mapped but below this => possible semantic drift. The weak line is the
# matrix's own threshold + WEAK_MARGIN, so it follows each representation's
# score scale; for the classic 0.50 threshold that is this 0.65.
WEAK_MAP_SCORE = DEFAULT_THRESHOLD + WEAK_MARGIN


def weak_line(matrix: TraceabilityMatrix) -> float:
    return round(matrix.threshold + WEAK_MARGIN, 4)


def _row(file, scenario, line, step_text, smell, matched_text, exact_fix, segment=""):
    return {
        "file": file, "scenario": scenario or "(implicit)", "line": line,
        "step_text": step_text or "", "smell": smell,
        "matched_text": matched_text or "", "exact_fix": exact_fix,
        "segment": segment or "",
    }


def detect_orphaned_steps(matrix: TraceabilityMatrix) -> List[Dict[str, Any]]:
    rows = []
    for l in matrix.links:
        if l.orphaned:
            rows.append(_row(
                l.spec_file, l.scenario, l.step_line, l.step_text,
                "Orphaned Step",
                f"closest implementation {l.matched_function or 'n/a'} scored "
                f"{l.score:.2f} (< threshold {matrix.threshold:.2f})",
                "No implementation maps to this step. Add a matching @step "
                "definition, or reword the step to match an existing one.",
                l.segment))
    return rows


def detect_weak_mappings(matrix: TraceabilityMatrix,
                         weak_score: Optional[float] = None) -> List[Dict[str, Any]]:
    if weak_score is None:
        weak_score = weak_line(matrix)
    rows = []
    for l in matrix.links:
        if not l.orphaned and l.score < weak_score:
            rows.append(_row(
                l.spec_file, l.scenario, l.step_line, l.step_text,
                "Weak Step Mapping",
                f"{l.matched_function} (similarity {l.score:.2f}, "
                f"confidence {l.confidence:.2f})",
                "Step wording is only weakly similar to its mapped implementation "
                "(possible semantic drift). Align the step text with the step "
                "definition, or split/clarify the step.",
                l.segment))
    return rows


def detect_unmapped_implementations(matrix: TraceabilityMatrix) -> List[Dict[str, Any]]:
    rows = []
    for im in matrix.unmapped_impls:
        what = ("Gauge concept" if getattr(im, "kind", "step") == "concept"
                else "@step implementation")
        rows.append(_row(
            im.file, "(implementation)", im.line_no, im.step_text,
            "Unmapped Step Implementation",
            im.function,
            f"This {what} is never referenced by any specification "
            "step. Remove it, or add a spec step that uses it."))
    return rows


def detect_mapping_smells(matrix: TraceabilityMatrix,
                          weak_score: Optional[float] = None) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    rows.extend(detect_orphaned_steps(matrix))
    rows.extend(detect_weak_mappings(matrix, weak_score))
    rows.extend(detect_unmapped_implementations(matrix))
    return rows


def enrich_with_segments(rows: List[Dict[str, Any]], project: gp.GaugeProject
                         ) -> List[Dict[str, Any]]:
    """Back-fill a `segment` label onto single-level detector rows by (file,line).
    Requires the project to have been segmented first (Step.segment set)."""
    lookup: Dict[tuple, str] = {}
    for spec in project.specs:
        for step in spec.all_steps:
            lookup[(spec.spec_id, step.line_no)] = step.segment
    for r in rows:
        if "segment" not in r or not r["segment"]:
            r["segment"] = lookup.get((r.get("file"), r.get("line")), "")
    return rows


def run_mapping_pipeline(root: str, threshold: Optional[float] = None,
                         representation: str = "combined",
                         segmenter: Optional[Segmenter] = None,
                         engine: Optional[MappingEngine] = None,
                         specs_subdir: str = "specs") -> Dict[str, Any]:
    """Load -> segment -> map -> detect mapping smells. Returns a dict with the
    project, traceability matrix, segment counts, and mapping-smell rows.
    `specs_subdir` may be absolute, for projects whose specs are not in
    <root>/specs."""
    project = gp.load_project(root, specs_subdir=specs_subdir)
    seg = segmenter or Segmenter(load_model=True)
    segment_counts = seg.segment_project(project)
    eng = engine or MappingEngine(threshold=threshold, representation=representation)
    matrix = eng.map_project(project)
    smells = detect_mapping_smells(matrix)
    return {
        "project": project,
        "matrix": matrix,
        "segment_counts": segment_counts,
        "mapping_smells": smells,
    }


def full_analysis(root: str, threshold: Optional[float] = None,
                  representation: str = "combined",
                  segmenter: Optional[Segmenter] = None,
                  engine: Optional[MappingEngine] = None,
                  specs_subdir: str = "specs") -> Dict[str, Any]:
    """End-to-end: single-level detector rows (smell_analysis) + mapping-level
    smells, all segment-tagged, plus the traceability matrix. This is the
    integrated FR-005 output the report/dashboard consume."""
    import smell_analysis as sa

    result = run_mapping_pipeline(root, threshold, representation,
                                  segmenter=segmenter, engine=engine,
                                  specs_subdir=specs_subdir)
    project: gp.GaugeProject = result["project"]

    detector_rows: List[Dict[str, Any]] = []
    for spec in project.specs:
        try:
            text = gp.read_text(spec.path)
            detector_rows.extend(sa.analyze_text(spec.spec_id, text))
        except OSError:
            pass
    # Cross-file duplicates need the whole corpus (analyze_text sees one file),
    # so add them here exactly as smell_analysis.main() does; without this the
    # combined report silently lacked a smell type the dashboard shows.
    specs_dir = os.path.join(root, specs_subdir)
    detector_rows.extend(sa.detect_duplicate_across_files(
        sa.collect_step_occurrences(specs_dir, detector_rows)))
    enrich_with_segments(detector_rows, project)

    combined = detector_rows + result["mapping_smells"]
    result["detector_smells"] = detector_rows
    result["all_smells"] = combined
    return result


if __name__ == "__main__":
    import sys
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    res = run_mapping_pipeline(root)
    m: TraceabilityMatrix = res["matrix"]
    smells = res["mapping_smells"]
    by_type: Dict[str, int] = {}
    for s in smells:
        by_type[s["smell"]] = by_type.get(s["smell"], 0) + 1
    print(f"Segments: {res['segment_counts']}")
    print(f"Mapping: {m.mapped_count} mapped / {m.orphan_count} orphaned "
          f"({m.coverage:.0%} coverage)")
    print(f"Mapping smells: {by_type} (total {len(smells)})")
