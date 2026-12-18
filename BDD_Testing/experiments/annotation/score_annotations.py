#!/usr/bin/env python
"""
Score the annotation study once both annotators have filled in their workbook.

    python experiments/annotation/score_annotations.py

1. Agreement between the two annotators — Cohen's kappa per smell type, overall,
   and for the correct-implementation choice.
2. Disagreements are written to study/adjudication.xlsx. The team resolves each
   one together (fill "Final codes" / "Final implementation") and re-runs this
   script. Until every disagreement is resolved the results are PROVISIONAL:
   only items both annotators agreed on are used as ground truth.
3. The tool is scored against that ground truth — precision / recall / F1 per
   smell type (micro and macro), with and without the project's own fixture
   corpus, and mapping accuracy for every available mapping mode.

Outputs: experiments/results/annotation_results.{md,json}
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import defaultdict

from common import (COLUMNS, NO_IMPL, NOT_APPLICABLE, RESULTS, STEP_SMELLS, STUDY_DIR,
                    parse_codes)

from evaluation import cohen_kappa, kappa_label, prf     # noqa: E402

OWN_PREFIX = "BDD_Testing"


# ------------------------------------------------------------- reading
def read_workbook(path):
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True, data_only=True)["Steps"]
    rows = list(ws.iter_rows(values_only=True))
    head = [str(h).strip() if h is not None else "" for h in rows[0]]
    missing = [c for c in COLUMNS if c not in head]
    if missing:
        raise ValueError(f"{os.path.basename(path)}: missing columns {missing}")
    ix = {c: head.index(c) for c in COLUMNS}
    out, errors = {}, []
    for r in rows[1:]:
        if not r or r[ix["ID"]] is None:
            continue
        rid = str(r[ix["ID"]]).strip()
        raw = r[ix["Smell codes"]]
        try:
            codes = None if raw is None or str(raw).strip() == "" else parse_codes(raw)
        except ValueError as e:
            errors.append(f"{rid}: {e}")
            codes = None
        impl = r[ix["Correct implementation"]]
        impl = None if impl is None or str(impl).strip() == "" else str(impl).strip()
        out[rid] = {"id": rid, "repo": r[ix["Repo"]], "file": r[ix["File"]], "line": int(r[ix["Line"]]),
                    "scenario": r[ix["Scenario"]], "step": r[ix["Step"]], "codes": codes, "impl": impl}
    return out, errors


def read_adjudication(path):
    if not os.path.exists(path):
        return {}
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True, data_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    head = [str(h).strip() if h else "" for h in rows[0]]
    out = {}
    for r in rows[1:]:
        if not r or r[0] is None:
            continue
        rec = dict(zip(head, r))
        fc = rec.get("Final codes")
        fi = rec.get("Final implementation")
        out[str(rec["ID"]).strip()] = {
            "codes": None if fc is None or str(fc).strip() == "" else parse_codes(fc),
            "impl": None if fi is None or str(fi).strip() == "" else str(fi).strip(),
            "needs_codes": bool(rec.get("Codes disagree")),
            "needs_impl": bool(rec.get("Implementation disagrees")),
        }
    return out


def write_adjudication(path, items):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Resolve"
    ws.append(["ID", "Repo", "File", "Line", "Step", "A codes", "B codes", "Codes disagree",
               "Final codes", "A implementation", "B implementation", "Implementation disagrees",
               "Final implementation"])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0F766E")
    fmt = lambda s: "; ".join(sorted(s)) if s else "none"
    for it in items:
        ws.append([it["id"], it["repo"], it["file"], it["line"], it["step"],
                   fmt(it["a_codes"]), fmt(it["b_codes"]), "yes" if it["codes_dis"] else "",
                   "" if it["codes_dis"] else fmt(it["a_codes"]),
                   it["a_impl"] or "", it["b_impl"] or "", "yes" if it["impl_dis"] else "",
                   "" if it["impl_dis"] else (it["a_impl"] or "")])
    for col, w in zip("ABCDEFGHIJKLM", (8, 24, 30, 6, 60, 26, 26, 10, 26, 34, 34, 10, 34)):
        ws.column_dimensions[col].width = w
    wb.save(path)


# --------------------------------------------------------- predictions
def tool_predictions(items):
    """Smells the detector reports on each sampled step's line, and the
    implementation each mapping mode picks for it."""
    import smell_analysis as sa
    import gauge_parser as gp
    from sample_steps import discover_projects
    from mapping_engine import MappingEngine, sbert_available
    from feature_extractor import FeatureExtractor

    where = {label: (root, specs) for label, root, specs in discover_projects()}
    smells, maps = {}, defaultdict(dict)
    by_file = defaultdict(list)
    for it in items.values():
        by_file[(it["repo"], it["file"])].append(it)
    for (repo, rel), its in by_file.items():
        root, specs = where[repo]
        text = sa.read_spec_text(os.path.join(specs, rel))
        rows = sa.analyze_text(rel, text)
        for it in its:
            smells[it["id"]] = {r["smell"] for r in rows
                                if r.get("line") == it["line"] and r["smell"] in STEP_SMELLS}

    modes = ["tfidf", "combined"] + (["sbert"] if sbert_available() else [])
    for repo in {it["repo"] for it in items.values()}:
        root, specs = where[repo]
        project = gp.load_project(root, specs_subdir=specs)
        if not project.impls:
            continue
        for mode in modes:
            eng = (MappingEngine(extractor=FeatureExtractor(nlp=None), representation="tfidf")
                   if mode == "tfidf" else MappingEngine(representation=mode))
            m = eng.map_project(project)
            idx = {(l.spec_file, l.step_line): l for l in m.links}
            for it in items.values():
                if it["repo"] == repo:
                    l = idx.get((it["file"], it["line"]))
                    if l is not None:
                        maps[mode][it["id"]] = NO_IMPL if l.orphaned else l.matched_step_text
    return smells, dict(maps), modes


# ------------------------------------------------------------- scoring
def smell_scores(gold, pred, ids):
    per = {}
    tp_all = fp_all = fn_all = 0
    for s in STEP_SMELLS:
        tp = sum(1 for i in ids if s in gold[i] and s in pred[i])
        fp = sum(1 for i in ids if s not in gold[i] and s in pred[i])
        fn = sum(1 for i in ids if s in gold[i] and s not in pred[i])
        tp_all, fp_all, fn_all = tp_all + tp, fp_all + fp, fn_all + fn
        if tp + fp + fn:
            per[s] = prf(tp, fp, fn).to_dict()
    micro = prf(tp_all, fp_all, fn_all).to_dict()
    fs = [v["f1"] for v in per.values()]
    macro = round(sum(fs) / len(fs), 4) if fs else 0.0
    return {"per_type": per, "micro": micro, "macro_f1": macro, "n_items": len(ids)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Score the two-annotator study.")
    ap.add_argument("--study", default=STUDY_DIR)
    ap.add_argument("--out", default=RESULTS)
    ap.add_argument("--no-tool", action="store_true", help="agreement only (skip scoring the tool)")
    ap.add_argument("--unseen-vs", metavar="MANIFEST",
                    help="also score only the steps whose wording does not occur in this earlier "
                         "study's manifest (held-out round: wording never seen while fixing rules)")
    args = ap.parse_args(argv)

    a, ea = read_workbook(os.path.join(args.study, "annotation_A.xlsx"))
    b, eb = read_workbook(os.path.join(args.study, "annotation_B.xlsx"))
    if ea or eb:
        print("Fix these labels first:")
        for e in ea:
            print("  annotation_A:", e)
        for e in eb:
            print("  annotation_B:", e)
        return 2
    ids = sorted(set(a) & set(b))
    both = [i for i in ids if a[i]["codes"] is not None and b[i]["codes"] is not None]
    unlabelled = len(ids) - len(both)
    if not both:
        print(f"No step is labelled by both annotators yet ({len(ids)} steps in the study).")
        return 1

    # ---- agreement
    kappas = {}
    for s in STEP_SMELLS:
        va = [s in a[i]["codes"] for i in both]
        vb = [s in b[i]["codes"] for i in both]
        if any(va) or any(vb):
            kappas[s] = {"kappa": round(cohen_kappa(va, vb), 4), "a": sum(va), "b": sum(vb)}
    flat_a = [s in a[i]["codes"] for i in both for s in STEP_SMELLS]
    flat_b = [s in b[i]["codes"] for i in both for s in STEP_SMELLS]
    overall = cohen_kappa(flat_a, flat_b)
    exact = sum(1 for i in both if a[i]["codes"] == b[i]["codes"]) / len(both)
    map_ids = [i for i in both if a[i]["impl"] not in (None, NOT_APPLICABLE)
               and b[i]["impl"] not in (None, NOT_APPLICABLE)]
    map_kappa = cohen_kappa([a[i]["impl"] for i in map_ids], [b[i]["impl"] for i in map_ids]) if map_ids else float("nan")

    # ---- adjudication / gold
    adj_path = os.path.join(args.study, "adjudication.xlsx")
    adj = read_adjudication(adj_path)
    dis = []
    for i in both:
        cd = a[i]["codes"] != b[i]["codes"]
        idis = i in map_ids and a[i]["impl"] != b[i]["impl"]
        if cd or idis:
            dis.append({"id": i, "repo": a[i]["repo"], "file": a[i]["file"], "line": a[i]["line"],
                        "step": a[i]["step"], "a_codes": a[i]["codes"], "b_codes": b[i]["codes"],
                        "codes_dis": cd, "a_impl": a[i]["impl"], "b_impl": b[i]["impl"], "impl_dis": idis})
    if dis and not adj:
        write_adjudication(adj_path, dis)
    gold, gold_impl, unresolved = {}, {}, 0
    for i in both:
        d = next((x for x in dis if x["id"] == i), None)
        r = adj.get(i, {})
        if d and d["codes_dis"]:
            if r.get("codes") is None:
                unresolved += 1
            else:
                gold[i] = r["codes"]
        else:
            gold[i] = a[i]["codes"]
        if i in map_ids:
            if d and d["impl_dis"]:
                if r.get("impl"):
                    gold_impl[i] = r["impl"]
            else:
                gold_impl[i] = a[i]["impl"]
    final = unresolved == 0 and unlabelled == 0

    result = {
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "status": "final" if final else "provisional",
        "steps_in_study": len(ids), "labelled_by_both": len(both), "unlabelled": unlabelled,
        "disagreements": len(dis), "unresolved": unresolved,
        "agreement": {"overall_kappa": round(overall, 4), "overall_label": kappa_label(overall),
                      "exact_set_agreement": round(exact, 4), "per_type": kappas,
                      "mapping_kappa": None if map_kappa != map_kappa else round(map_kappa, 4),
                      "mapping_items": len(map_ids)},
    }

    if not args.no_tool:
        pred, maps, modes = tool_predictions({i: a[i] for i in gold})
        gid = sorted(gold)
        result["tool"] = {"all": smell_scores(gold, pred, gid),
                          "real_projects_only": smell_scores(gold, pred, [i for i in gid if not str(a[i]["repo"]).startswith(OWN_PREFIX)])}
        if args.unseen_vs:
            import csv
            import re
            norm = lambda s: re.sub(r"\s+", " ", str(s).strip().lower())
            with open(args.unseen_vs, encoding="utf-8-sig") as f:
                seen = {norm(r["step_text"]) for r in csv.DictReader(f)}
            result["tool"]["unseen_wording"] = smell_scores(gold, pred, [i for i in gid if norm(a[i]["step"]) not in seen])
        macc = {}
        for mode in modes:
            got = [(gold_impl[i], maps.get(mode, {}).get(i)) for i in gold_impl]
            got = [(g, p) for g, p in got if p is not None]
            if got:
                macc[mode] = {"accuracy": round(sum(1 for g, p in got if g == p) / len(got), 4), "n": len(got)}
        result["tool"]["mapping"] = macc

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "annotation_results.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=list)
    with open(os.path.join(args.out, "annotation_results.md"), "w", encoding="utf-8") as f:
        f.write(render(result))
    print(render(result))
    if dis and not final:
        print(f"\n{len(dis)} disagreement(s): resolve them together in {adj_path} "
              "(fill the 'Final' columns), then run this script again.")
    return 0


def render(r) -> str:
    ag = r["agreement"]
    L = ["# Annotation study — results", "",
         f"Generated {r['generated']} · status: **{r['status'].upper()}**", "",
         f"- Steps in study: {r['steps_in_study']} · labelled by both annotators: {r['labelled_by_both']}"
         f" · still unlabelled: {r['unlabelled']}",
         f"- Disagreements: {r['disagreements']} · unresolved: {r['unresolved']}"]
    if r["status"] != "final":
        L.append("- **Provisional:** unresolved disagreements are excluded from the ground truth. "
                 "Resolve them in study/adjudication.xlsx before reporting.")
    L += ["", "## Agreement between annotators (Cohen's kappa)", "",
          f"- Overall (every step × smell type): **{ag['overall_kappa']:.3f}** ({ag['overall_label']})",
          f"- Steps where both chose exactly the same smells: {100 * ag['exact_set_agreement']:.1f}%",
          f"- Correct implementation: {('%.3f' % ag['mapping_kappa']) if ag['mapping_kappa'] is not None else 'n/a'}"
          f" over {ag['mapping_items']} steps", "",
          "| Smell type | kappa | agreement | A marked | B marked |", "|---|---|---|---|---|"]
    for s, v in sorted(ag["per_type"].items(), key=lambda kv: -kv[1]["kappa"]):
        L.append(f"| {s} | {v['kappa']:.3f} | {kappa_label(v['kappa'])} | {v['a']} | {v['b']} |")
    t = r.get("tool")
    if t:
        for key, title in (("all", "all projects"), ("real_projects_only", "real projects only (fixture corpus excluded)"),
                           ("unseen_wording", "steps whose wording was never seen while fixing rules")):
            if key not in t:
                continue
            sc = t[key]
            mi = sc["micro"]
            L += ["", f"## Tool vs ground truth — {title} ({sc['n_items']} steps)", "",
                  f"Micro precision **{mi['precision']:.3f}**, recall **{mi['recall']:.3f}**, F1 **{mi['f1']:.3f}** · macro F1 {sc['macro_f1']:.3f}", "",
                  "| Smell type | precision | recall | F1 | TP | FP | FN |", "|---|---|---|---|---|---|---|"]
            for s, v in sorted(sc["per_type"].items(), key=lambda kv: -(kv[1]["tp"] + kv[1]["fn"])):
                L.append(f"| {s} | {v['precision']:.3f} | {v['recall']:.3f} | {v['f1']:.3f} | {v['tp']} | {v['fp']} | {v['fn']} |")
        if t.get("mapping"):
            L += ["", "## Mapping accuracy vs annotators' chosen implementation", "",
                  "| Mode | accuracy | steps |", "|---|---|---|"]
            for mode, v in t["mapping"].items():
                L.append(f"| {mode} | {100 * v['accuracy']:.1f}% | {v['n']} |")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main())
