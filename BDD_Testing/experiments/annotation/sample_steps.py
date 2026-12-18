#!/usr/bin/env python
"""
Build the annotation study: sample spec steps from several Gauge projects and
write two identical, BLANK labelling workbooks (one per annotator).

    python experiments/annotation/sample_steps.py            # 400 steps
    python experiments/annotation/sample_steps.py --n 300 --force

Annotators never see the tool's output: the workbooks contain only the steps.
The tool's predictions are computed later, at scoring time
(score_annotations.py), from the same files.

Sampling: steps are spread evenly across projects (so one large repository
cannot dominate), drawn at random with a fixed seed (reproducible), and capped
by what each project has. The project's own fixture corpus is included but
flagged — its specs were written to contain smells, so results should also be
reported without it (score_annotations.py does both).

Outputs (experiments/annotation/study/):
  annotation_A.xlsx, annotation_B.xlsx   one per annotator, label in Excel
  manifest.csv                           the sample (no labels, no predictions)
"""

from __future__ import annotations

import argparse
import csv
import os
import random
import sys

from common import (CODES, COLUMNS, NO_IMPL, NOT_APPLICABLE, REAL_PROJECTS, ROOT,
                    SEED, STUDY_DIR)

import gauge_parser as gp                       # noqa: E402
import smell_analysis as sa                     # noqa: E402
from run_on_project import find_specs_dir       # noqa: E402

OWN = "BDD_Testing (fixture corpus)"


def discover_projects():
    """(label, project_root, specs_dir) for this project + every real project."""
    out = [(OWN, ROOT, os.path.join(ROOT, "specs"))]
    if os.path.isdir(REAL_PROJECTS):
        for name in sorted(os.listdir(REAL_PROJECTS)):
            root = os.path.join(REAL_PROJECTS, name)
            if name.startswith(("_", ".")) or not os.path.isdir(root):
                continue
            specs = find_specs_dir(root, None)
            if specs:
                out.append((name, root, specs))
    return out


def steps_of(specs_dir):
    occ = []
    for dirpath, _, files in os.walk(specs_dir):
        for f in sorted(files):
            if f.endswith(".spec"):
                path = os.path.join(dirpath, f)
                rel = os.path.relpath(path, specs_dir).replace(os.sep, "/")
                occ.extend(sa.spec_step_occurrences(path, rel))
    return occ


def impl_targets(root):
    """Mapping targets (@step texts + concept headings) of a Python project."""
    try:
        p = gp.load_project(root)
    except OSError:
        return []
    if not p.impls:
        return []
    return sorted({i.step_text for i in p.impls} | {c.name for c in p.concepts})


def allocate(sizes, n):
    """Spread n as evenly as possible over buckets, capped by bucket size."""
    alloc = {k: 0 for k in sizes}
    remaining = n
    open_ = [k for k in sizes if sizes[k] > 0]
    while remaining > 0 and open_:
        share = max(1, remaining // len(open_))
        for k in list(open_):
            take = min(share, sizes[k] - alloc[k], remaining)
            alloc[k] += take
            remaining -= take
            if alloc[k] >= sizes[k]:
                open_.remove(k)
            if remaining == 0:
                break
    return alloc


def write_workbook(path, rows, targets_by_repo):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    ws = wb.active
    ws.title = "Steps"
    ws.append(COLUMNS)
    head = PatternFill("solid", fgColor="0F766E")
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = head
    grey = PatternFill("solid", fgColor="EEEEEE")

    # implementation choices (all Python projects' targets) on a helper sheet
    impl_ws = wb.create_sheet("Implementations")
    impl_ws.append(["Implementation (step text or concept heading)"])
    all_targets = sorted({t for ts in targets_by_repo.values() for t in ts}) + [NO_IMPL]
    for t in all_targets:
        impl_ws.append([t])
    dv = DataValidation(type="list", formula1=f"=Implementations!$A$2:$A${len(all_targets) + 1}",
                        allow_blank=True, showErrorMessage=True,
                        errorTitle="Pick from the list", error="Choose an implementation from the list.")
    ws.add_data_validation(dv)

    for r in rows:
        mapping_cell = "" if targets_by_repo.get(r["repo"]) else NOT_APPLICABLE
        ws.append([r["id"], r["repo"], r["file"], r["line"], r["scenario"], r["step_text"],
                   "", mapping_cell, ""])
        row = ws.max_row
        if mapping_cell == NOT_APPLICABLE:
            ws.cell(row=row, column=8).fill = grey
        else:
            dv.add(ws.cell(row=row, column=8))
    for col, width in zip("ABCDEFGHI", (8, 26, 34, 6, 30, 70, 16, 46, 30)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows(min_row=2):
        row[5].alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "G2"

    codes = wb.create_sheet("Smell codes")
    codes.append(["Code", "Smell", "What it means"])
    for c in codes[1]:
        c.font = Font(bold=True)
    try:
        from_catalog = _catalog()
    except OSError:
        from_catalog = {}
    for code, name in CODES.items():
        codes.append([code, name, from_catalog.get(name, "")])
    codes.column_dimensions["A"].width = 7
    codes.column_dimensions["B"].width = 34
    codes.column_dimensions["C"].width = 100

    howto = wb.create_sheet("How to label", 0)
    for line in HOWTO:
        howto.append([line])
    howto.column_dimensions["A"].width = 120
    howto["A1"].font = Font(bold=True, size=14)
    wb.save(path)


def _catalog():
    """Smell descriptions from the dashboard catalog (single source)."""
    import re
    text = open(os.path.join(ROOT, "dashboard", "static", "smells.js"), encoding="utf-8").read()
    return {m.group(1): m.group(2) for m in
            re.finditer(r"'([^']+)':\s*\[\s*'[a-z]+',\s*'((?:[^'\\]|\\.)*)'\]", text)}


HOWTO = [
    "How to label this workbook",
    "",
    "Work ALONE. Do not discuss steps with the other annotator until you have both finished.",
    "",
    "1. Go to the 'Steps' sheet. Read each step (column F). Use Scenario and File for context only.",
    "2. In 'Smell codes' (column G) type the codes of EVERY smell you see in that step, separated by ';'",
    "   e.g.  S03; S12      If the step has no smell, type:  none      (do not leave it empty).",
    "   The codes and what each smell means are on the 'Smell codes' sheet.",
    "3. 'Correct implementation' (column H): for steps from Python projects, pick from the drop-down the",
    "   implementation this step should run, or '(no implementation)' if none fits. Grey cells (n/a) are",
    "   non-Python projects - skip them.",
    "4. 'Notes' is optional: anything unclear or debatable.",
    "",
    "Judge the step as written. Ask: would this smell make the test harder to read, trust or maintain?",
    "Do not guess what the tool would say - your independent judgement is the point.",
    "When both of you are done, run:  python experiments/annotation/score_annotations.py",
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Sample steps and create blank annotation workbooks.")
    ap.add_argument("--n", type=int, default=400, help="number of steps (default 400)")
    ap.add_argument("--force", action="store_true", help="overwrite an existing study")
    ap.add_argument("--out", default=STUDY_DIR)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--exclude", action="append", default=[],
                    help="manifest.csv of an earlier study; its steps are not sampled again "
                         "(used to draw a held-out test sample)")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    a_path = os.path.join(args.out, "annotation_A.xlsx")
    if os.path.exists(a_path) and not args.force:
        print(f"[stop] {a_path} already exists. Labels may be in progress; "
              "use --force to overwrite.")
        return 1

    used = set()
    for path in args.exclude:
        with open(path, encoding="utf-8-sig") as f:
            used |= {(r["repo"], r["file"], int(r["line"])) for r in csv.DictReader(f)}
    projects = discover_projects()
    pools, targets_by_repo = {}, {}
    for label, root, specs in projects:
        steps = [s for s in steps_of(specs) if (label, s["file"], s["line"]) not in used]
        for s in steps:
            s["repo"] = label
        pools[label] = steps
        targets_by_repo[label] = impl_targets(root)
        print(f"  {label:34s} {len(steps):5d} steps  "
              f"{'Python impls: ' + str(len(targets_by_repo[label])) if targets_by_repo[label] else 'no Python impls'}")

    rng = random.Random(args.seed)
    alloc = allocate({k: len(v) for k, v in pools.items()}, args.n)
    sample = []
    for label in pools:
        sample.extend(rng.sample(pools[label], alloc[label]))
    rng.shuffle(sample)    # interleave projects so order gives nothing away
    rows = []
    for i, s in enumerate(sample, 1):
        rows.append({"id": f"T{i:04d}", "repo": s["repo"], "file": s["file"], "line": s["line"],
                     "scenario": s["scenario"], "step_text": s["step_text"]})

    with open(os.path.join(args.out, "manifest.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["id", "repo", "file", "line", "scenario", "step_text"])
        w.writeheader()
        w.writerows(rows)
    for who in ("A", "B"):
        write_workbook(os.path.join(args.out, f"annotation_{who}.xlsx"), rows, targets_by_repo)
    print(f"\n  {len(rows)} steps sampled: " + ", ".join(f"{k} {v}" for k, v in alloc.items()))
    print(f"  Workbooks: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
