#!/usr/bin/env python
"""
Experiment 2 with LLM annotators (no human annotators available).

The SAME 400 sampled steps as the human study (study/manifest.csv) are labelled
by two independent LLM annotators, each a separate agent running on a different
model, that see ONLY the steps and the smell definitions - never the tool's
output, its rules or its source code, and never each other's labels.
Disagreements are resolved by a third, equally blind LLM adjudicator. The
existing scorer (score_annotations.py) then computes Cohen's kappa and grades
the tool, exactly as it would for people.

The human-study workbooks in study/ are left untouched, so a human study can
still be run later and compared with this one.

    python experiments/annotation/llm_study.py packet       # write the annotator packet
    python experiments/annotation/llm_study.py fill         # labels_A/B.csv -> workbooks
    python experiments/annotation/score_annotations.py --study experiments/annotation/study_llm \
           --out experiments/results/llm_annotation          # kappa + adjudication.xlsx
    python experiments/annotation/llm_study.py adjudicate   # adjudication_decisions.csv -> adjudication.xlsx
    (run score_annotations.py again for the final result)

Files in study_llm/:
  guide.md, definitions.md, steps.csv      what the annotators receive
  labels_A.csv, labels_B.csv               their answers (id, codes, impl, notes)
  annotation_A.xlsx, annotation_B.xlsx     the same answers in the scorer's format
  adjudication.xlsx                        disagreements (written by the scorer)
  adjudication_decisions.csv               the adjudicator's answers
"""

from __future__ import annotations

import argparse
import csv
import os
import sys

from common import CODES, NO_IMPL, NOT_APPLICABLE, STUDY_DIR, parse_codes

HERE = os.path.dirname(os.path.abspath(__file__))
LLM_DIR = os.path.join(HERE, "study_llm")          # set by --study


def _manifest():
    """The study's own manifest.csv, or the human study's (round 1 labelled
    the same 400 steps as the human study)."""
    own = os.path.join(LLM_DIR, "manifest.csv")
    path = own if os.path.exists(own) else os.path.join(STUDY_DIR, "manifest.csv")
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _targets_by_repo():
    from sample_steps import discover_projects, impl_targets
    return {label: impl_targets(root) for label, root, _ in discover_projects()}


def definitions_md() -> str:
    from sample_steps import _catalog
    cat = _catalog()
    lines = ["# Smell codes", "", "| Code | Smell | What it means |", "|---|---|---|"]
    for code, name in CODES.items():
        lines.append(f"| {code} | {name} | {cat.get(name, '').replace('|', '/')} |")
    return "\n".join(lines) + "\n"


GUIDE = """# Annotator guide - BDD step smells

You are one of two independent annotators. Label every step in steps.csv.

## Rules
- Work alone. Read ONLY this guide, definitions.md and steps.csv. Do not open any
  other file in the project (source code, results, reports, spreadsheets) and do
  not run any program: your independent judgement is what is being measured.
- Judge each step as written. Mark a smell only when a careful reviewer would
  agree it makes the step harder to read, trust or maintain. Judge the MEANING,
  not the presence of a keyword: "Check if the cart is empty" is a check, not a
  conditional; a word inside a quoted test value is data, not wording.
- A step can have several smells, or none.
- Use the Scenario and File columns as context only.

## Output - write {out}
CSV with header `id,codes,impl,notes`, one row per step id, all {n} ids:
- codes: smell codes separated by ';' (e.g. `S01;S23`), or `none`.
- impl: for rows whose Python implementations are listed below, the exact text of
  the implementation this step should run, or `{no_impl}` if none fits. For all
  other rows write `{na}`.
- notes: optional, short; quote the field if it contains a comma.

## Implementations (only for steps from these repositories)
{impls}
"""


def cmd_packet(_args) -> int:
    os.makedirs(LLM_DIR, exist_ok=True)
    rows = _manifest()
    targets = _targets_by_repo()
    with open(os.path.join(LLM_DIR, "steps.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "repo", "file", "scenario", "step", "choose_impl"])
        for r in rows:
            w.writerow([r["id"], r["repo"], r["file"], r["scenario"], r["step_text"],
                        "yes" if targets.get(r["repo"]) else "no (write n/a)"])
    impls = []
    for repo, ts in targets.items():
        if ts and any(r["repo"] == repo for r in rows):
            impls.append(f"### {repo}\n" + "\n".join(f"- {t}" for t in ts))
    with open(os.path.join(LLM_DIR, "definitions.md"), "w", encoding="utf-8") as f:
        f.write(definitions_md())
    for who in ("A", "B"):
        with open(os.path.join(LLM_DIR, f"guide_{who}.md"), "w", encoding="utf-8") as f:
            f.write(GUIDE.format(out=f"labels_{who}.csv", n=len(rows), no_impl=NO_IMPL,
                                 na=NOT_APPLICABLE, impls="\n\n".join(impls)))
    print(f"packet written to {LLM_DIR} ({len(rows)} steps)")
    return 0


def read_labels(path, ids, targets_for):
    """labels CSV -> {id: (codes_text, impl)}; validates every row."""
    out, errors = {}, []
    with open(path, encoding="utf-8-sig") as f:
        for rec in csv.DictReader(f):
            rid = (rec.get("id") or "").strip()
            if rid not in ids:
                errors.append(f"unknown id {rid!r}")
                continue
            codes = (rec.get("codes") or "").strip() or "none"
            try:
                parse_codes(codes)
            except ValueError as e:
                errors.append(f"{rid}: {e}")
            impl = (rec.get("impl") or "").strip()
            allowed = targets_for(rid)
            if allowed:
                if impl not in allowed and impl != NO_IMPL:
                    errors.append(f"{rid}: implementation {impl!r} is not in the list")
            else:
                impl = NOT_APPLICABLE
            out[rid] = (codes, impl)
    missing = sorted(set(ids) - set(out))
    if missing:
        errors.append(f"{len(missing)} ids missing, e.g. {missing[:5]}")
    return out, errors


def cmd_fill(_args) -> int:
    from openpyxl import load_workbook
    from sample_steps import write_workbook
    rows = _manifest()
    targets = _targets_by_repo()
    repo_of = {r["id"]: r["repo"] for r in rows}
    ids = set(repo_of)
    bad = False
    for who in ("A", "B"):
        labels, errors = read_labels(os.path.join(LLM_DIR, f"labels_{who}.csv"), ids,
                                     lambda rid: targets.get(repo_of[rid]) or [])
        if errors:
            bad = True
            print(f"labels_{who}.csv:")
            for e in errors[:30]:
                print("  ", e)
            continue
        path = os.path.join(LLM_DIR, f"annotation_{who}.xlsx")
        write_workbook(path, [dict(r, id=r["id"], line=int(r["line"])) for r in rows], targets)
        wb = load_workbook(path)
        ws = wb["Steps"]
        for row in ws.iter_rows(min_row=2):
            rid = row[0].value
            if rid in labels:
                row[6].value, row[7].value = labels[rid]
        wb.save(path)
        print(f"annotation_{who}.xlsx filled ({len(labels)} steps)")
    return 2 if bad else 0


ADJ_GUIDE = """# Adjudicator guide

Two independent annotators labelled BDD steps with the smell codes in
definitions.md. disagreements.csv lists every step where they differ. You are
the adjudicator: decide the correct answer for each row.

## Rules
- Read ONLY this guide, definitions.md, guide_A.md (the annotators' instructions,
  including the implementation list) and disagreements.csv. Do not open any other
  project file and do not run any program.
- The two answers are shown as "annotator 1" and "annotator 2" in random order;
  neither is more reliable. You may choose either answer or a different one.
- Apply the same principle the annotators were given: mark a smell only when a
  careful reviewer would agree it makes the step harder to read, trust or
  maintain, judging meaning rather than keywords.

## Output - write adjudication_decisions.csv
Header `id,final_codes,final_impl,reason`, one row per id in disagreements.csv:
- final_codes: codes separated by ';' or `none` (fill it for every row).
- final_impl: only where impl_disagrees is yes - the exact implementation text
  from the list, or `{no_impl}`; otherwise leave empty.
- reason: one short phrase.
"""


def cmd_adjpacket(_args) -> int:
    import random
    from openpyxl import load_workbook
    ws = load_workbook(os.path.join(LLM_DIR, "adjudication.xlsx"), read_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    head = [str(h) for h in rows[0]]
    rng = random.Random(7)
    scen = {r["id"]: r["scenario"] for r in _manifest()}
    with open(os.path.join(LLM_DIR, "disagreements.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "file", "scenario", "step", "codes_1", "codes_2", "codes_disagree",
                    "impl_1", "impl_2", "impl_disagrees"])
        for r in rows[1:]:
            d = dict(zip(head, r))
            pair = [(d["A codes"], d["A implementation"]), (d["B codes"], d["B implementation"])]
            rng.shuffle(pair)
            w.writerow([d["ID"], d["File"], scen.get(d["ID"], ""), d["Step"], pair[0][0], pair[1][0],
                        d["Codes disagree"] or "", pair[0][1] or "", pair[1][1] or "",
                        d["Implementation disagrees"] or ""])
    with open(os.path.join(LLM_DIR, "adjudicator_guide.md"), "w", encoding="utf-8") as f:
        f.write(ADJ_GUIDE.format(no_impl=NO_IMPL))
    print(f"{len(rows) - 1} disagreements written to disagreements.csv")
    return 0


def cmd_adjudicate(_args) -> int:
    from openpyxl import load_workbook
    adj = os.path.join(LLM_DIR, "adjudication.xlsx")
    dec = os.path.join(LLM_DIR, "adjudication_decisions.csv")
    with open(dec, encoding="utf-8-sig") as f:
        decisions = {r["id"].strip(): r for r in csv.DictReader(f)}
    wb = load_workbook(adj)
    ws = wb.active
    head = [c.value for c in ws[1]]
    col = {h: i for i, h in enumerate(head)}
    done = missing = 0
    for row in ws.iter_rows(min_row=2):
        rid = str(row[col["ID"]].value).strip()
        d = decisions.get(rid)
        need_c = bool(row[col["Codes disagree"]].value)
        need_i = bool(row[col["Implementation disagrees"]].value)
        if d is None:
            missing += need_c or need_i
            continue
        if need_c:
            parse_codes(d["final_codes"])                    # validate
            row[col["Final codes"]].value = d["final_codes"].strip() or "none"
        if need_i:
            row[col["Final implementation"]].value = d["final_impl"].strip()
        done += 1
    wb.save(adj)
    print(f"{done} decisions applied; {missing} disagreements without a decision")
    return 1 if missing else 0


def main(argv=None) -> int:
    global LLM_DIR
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--study", default=LLM_DIR,
                    help="study folder (default study_llm = development round; study_llm_test = held-out round)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("packet", "fill", "adjpacket", "adjudicate"):
        sub.add_parser(name)
    args = ap.parse_args(argv)
    LLM_DIR = os.path.abspath(args.study)
    return {"packet": cmd_packet, "fill": cmd_fill, "adjpacket": cmd_adjpacket,
            "adjudicate": cmd_adjudicate}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
